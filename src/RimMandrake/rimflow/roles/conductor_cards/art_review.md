# Card: an art review with him

Read this card before you show the user any picture to judge: creature, plant, building, item or icon art, a render, or a
design mockup. The rules: `CLAUDE.md` §Art and `design/RimMandrake/standing_rulings.md` §Canon stands beside every
creature picture he judges. The skill:
`skills/rimworld-review-sheets/SKILL.md`.

## Before he sees a picture
- Look for art that exists before you queue more: `python3 src/RimMandrake/Utils/artpipe/artpipe_state.py find`, and
  the `.decisions.json` files of the sheets.
- A judge agent that did not make the art checks each picture against canon and against the kept pictures of the
  creature (`design/RimMandrake/art_judge_brief.md`). Remove each picture that fails. Never offer the user a picture that
  the judge would call bad.
- Look at every image yourself before the user sees it. Never forward a run's review page unread. A review page is for
  agents, not for the user.
- Downscale a large page to about 760 px wide before you look at it. One full-size sheet page can cost a large part of
  the context.

## What he sees
- One clean pick image for each decision: `python3 src/RimMandrake/Utils/art/pick_image.py`. Each option is large and
  labelled (A, B and what differs). The current art in the game stands beside it where it exists. Canon stands beside
  a creature. Size is true where size matters.
- Nothing else is on the image: no working pieces, facings atlases, validator panels or pipeline rows.
- On the user's phone: chat text and single images, never a whole sheet or an `.html` file. Build a phone set with
  `python3 src/RimMandrake/Utils/art/chat_review.py <job ids>` (full size alone, true scale, facings), read each
  image, then send them in small batches.
- A visual that moves or has depth (water, a pit, a scorch) is judged in the game on a review map, not on a sheet
  (`walk.md`).
- A visual design decision starts with offline picture options. The user picks one, and the pick then goes into the game.

## His answers
- Install the user's accept in the same turn: `art.py install --owner-said "<his words>"`
  (`src/RimMandrake/Utils/art/art.py`). The user's marks on a sheet are applied by `art.py enact`.
- The user's ✕ deletes the picture for good and bans it. Only `art.py unban <sha> --owner-said "<his words>"` lifts a ban.
- Only the user replaces a picture that the user kept (one of the user's acts). A redraw takes its design from canon and from the
  kept pictures of the creature.
- A taste call that is not the user's is a delegated call: a judge agent makes it, logged `--why "delegated: <class>"`.

Art runs on its own schedule: a mod hold or the game work pause does not stop an art run (`CLAUDE.md` §Art).
