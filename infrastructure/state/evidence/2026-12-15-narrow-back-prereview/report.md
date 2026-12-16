# Narrow-back pre-review, 2026-12-15

Ticket: RIMMANDRAKE_PRE_REVIEW_THE_34_NARROW_BACK_PICK_PAGES_115. LEFT OPEN for the owner’s decisions. No creature art, game, deployment, or pipeline code changed.

## Result

Codex looked at all 34 original pages and all 115 rows. The first gpt_consult.py review also covers all 115 rows. None of the original pages is ready to present: none includes the required human-scale comparison. The original pages also contain obsolete questions and some proposed installs whose changed east and south views are hidden.

A new presentation contains 36 choices on 17 pages. The existing pick_image.py builder composed the pages from the original row images and the measured human-scale panels of the original gated sheet. Codex inspected all 17 pages. A separate gpt_consult.py delivery review returned **36 DELIVERABLE, 0 HOLD**. The source of the sizes is the stated 2026-11-27 def dump; these are composed panels, not new live captures. Unanswered rows authorize no change. R commissions a redraw; no completed redraw is offered for those rows.

The remaining 79 rows are withheld, with a row-specific reason in rows.json. A withheld row does not grant permission to replace kept art, settle its design, or delete the creature. Some questions are already answered; others have unsupported outline-width premises, hidden changed facings, mixed decision scopes, unusable canon detail, or missing measurements for the offered slot. The review makes no new redraw commission. Reconsider a withheld row only with the missing evidence or a corrected presentation; the row record preserves the exact texture and its candidate hashes.

## Decisions already answered

- OWNER 2026-12-11T17:48:36Z: “CrimsonOpee approved (new view diagonal try). Blarth Swimming: Approved. Klorslug approved.” The narrow-view map actually offers adult Klorslug at #17, and land Blarth/BlarthV_C at #37; Klorslug_j and Blarth_Swimming are absent. Removing those whole species would lose unanswered questions. #17 and #37 remain explicitly limited to the adult/land textures. CrimsonOpee #50 is removed from presentation.
- OWNER 2026-12-11T18:24:19Z closed the Murrin keep/revert line: “NEW Murrin approved.” Current origin/main MurrinCatch bytes still hash to b91048586294e0b5c775652d1c27955bf0442a67aa9250bd5309df58ae7c0944. No new answer or install is owed by this line.
- OWNER 2026-12-11T18:24:30Z: “Blixus, the Canon is pretty clear... all three \"now in game\" are horrible, total regeneration.” The event names the swimming Blixus page. That settles the requested swimming-side question; the existing redraw line carries execution. The swimming-page answer supplies no authority over walking Blixus. The first GPT review conflated those slots; Codex rejected that DROP rationale. Walking Blixus #38 is withheld for its unverified separate question, not marked answered by the swimming ruling.
- Iliss #65 is obsolete too: the owner’s further-turned diagonal request and later acceptance supersede the old front/back pair. Both current source pictures differ from the old sheet. The old question is withheld.
- The first GPT review treated a previous Convor keep as necessarily settling a later size review. Codex did not adopt that inference. Convor #47 is withheld because no measured scale panel for the offered female slot was available.

## Readings

At source snapshot 6266eb6a39a215aba4817d6af7b5b300310e5b0a, the comparison of 250 original front/back references found 244 unchanged, 4 changed (CrimsonOpee and Iliss), and 2 unresolved donor references (TruffleMole, which has no tracked current texture path). The comparison reads repository bytes; deployed art was not checked.

All 18 candidate target files of the surviving presentation still match their recorded base hashes. The 18 proposed pictures belong to 17 rows; the other 19 surviving rows offer a redraw commission or a keep only. Seven original rows contain additional changed facings that were never pictured: #2, #8, #10, #15, #21, #24 and #35. Those rows are withheld rather than offering unseen changes.

The operational check first failed on the original manifest: **115 rows, 138 faults**, including missing scale panels and the settled questions. The same check passed on the prepared manifest: **36 rows, 0 faults**. Adult Klorslug and both land Blarth textures remain; approved juvenile and swimming textures remain absent. This checks the review data and omission discipline, not artistic merit; both visual reviews supply the latter evidence.

## Next act and application

The owner returns W/R/K choices by the original row numbers on the newly prepared pages. #3 covers both labelled Bedbug sets; #37 covers both labelled land Blarth sets. A more specific answer can name either texture. No answer is imputed to an unmentioned row. Preserve every unlisted slot.

The old narrow_views_apply.py defaults unmentioned rows by group. Do not feed a partial reply or this presentation into that helper as though the original sheet had been returned. After an actual answer, make a map containing only explicitly answered texture scopes and supply every answer explicitly; check every candidate base again. This job stops before an owner act. The line stays open; no close or install is claimed.

## Evidence files outside the checkout

All paths below are absolute on SteveDesktop unless marked Archmagi. The inventory lists every copied image and supporting artifact with its digest.

- `/home/mandrake/rm/runs/conductor_jobs/939a0828412847e388623cfcaf29b569/artifact_inventory.json`
- `/home/mandrake/rm/runs/conductor_jobs/939a0828412847e388623cfcaf29b569/gpt_review.md`
- `/home/mandrake/rm/runs/conductor_jobs/939a0828412847e388623cfcaf29b569/prepared/gpt_delivery_review.md`
- `/home/mandrake/rm/runs/conductor_jobs/939a0828412847e388623cfcaf29b569/own_review.json`
- `/home/mandrake/rm/runs/conductor_jobs/939a0828412847e388623cfcaf29b569/freshness.json`
- `/home/mandrake/rm/runs/conductor_jobs/939a0828412847e388623cfcaf29b569/candidate_freshness.txt`
- `/home/mandrake/rm/runs/conductor_jobs/939a0828412847e388623cfcaf29b569/murrin_tip.txt`
- `/home/mandrake/rm/runs/conductor_jobs/939a0828412847e388623cfcaf29b569/check_review.py`
- `/home/mandrake/rm/runs/conductor_jobs/939a0828412847e388623cfcaf29b569/red.txt`
- `/home/mandrake/rm/runs/conductor_jobs/939a0828412847e388623cfcaf29b569/green.txt`
- `/home/mandrake/rm/runs/conductor_jobs/939a0828412847e388623cfcaf29b569/prepared/pages.json`

Not seen: a new live game, deployed art on any game, the owner’s choices on the new pages, a current measurement for the missing scale slots, and the two unresolved donor texture files. No game or bridge was used. The first Windows SSH door refused authentication; the documented archmagi-wsl door supplied all 34 images and their supporting assets.

## Prepared delivery

Archmagi serves the new PNG pages at http://localhost:41595/ (01.png through 17.png); choices return in chat by numbered row. The image server is read-only and provides no pick controls. The HTTP check read all 17 served pages, returned 200 for each, and matched each page to the digest reviewed by GPT and Codex. The original 34 pages remain unchanged and are not the delivery.

Archmagi output folder: `/mnt/d/ClaudeWork/rimmandrake/showings/owner_looks_20261215/narrow_back_prereview_939a0828`. HTTP evidence: `/home/mandrake/rm/runs/conductor_jobs/939a0828412847e388623cfcaf29b569/http_check.txt`.

The open_front.py commands opened the directory and then 01.png in Chrome on Archmagi, each reporting IN FRONT and the matching Chrome window title. The owner was asked for explicit numbered choices in the active chat. Open-command evidence: `/home/mandrake/rm/runs/conductor_jobs/939a0828412847e388623cfcaf29b569/opened.txt`. An optional OS desktop capture was NOT READ: system_screenshot.py exited 2 because Windows Python was not on PATH; no desktop screenshot is claimed.
