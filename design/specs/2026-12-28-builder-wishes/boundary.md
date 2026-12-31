# BOUNDARY: a builder's picture wish reaches the painters, and the picture comes back judged, Design Version 0.2.0

Line: `RIMMANDRAKE_FEED_THE_IDLE_PAINTERS_FROM_THE_BUILDERS_ART`, written 2026-12-28. Before it, 37 HanSolo runs had written
`outbox/art_wanted.md`, no program read one of them, and the painters had nothing to draw since midnight.

Code: `src/RimMandrake/Utils/artpipe/builder_wishes.py` (the lists, the drawing jobs, the judging, the letters) and
`src/RimMandrake/Utils/artpipe/idle_fill.py` (its builders step only). Tests:
`src/RimMandrake/Utils/artpipe/selftest_builder_wishes.py`, each `t_` function one promise by name, and one case in
`selftest_idle_fill.py`. No test asks a live model or draws.

## ACCEPTS

- `<HanSolo>/runs/<run>/outbox/art_wanted.json`: one list of wishes, most seen first. The head of `builder_wishes.py` holds
  the fields.
- The queue folder of the art pipeline (`ARTPIPE_STATE_DIR`). Each job is filed through `fill_queue.py`.

## PROMISES of the feeder

- **an-empty-queue-takes-a-builders-wish.** A tick with an empty queue and no owed picture of its own files the open wishes.
- **the-feeders-own-lists-come-first.** A tick that filed from its own lists does not read the builders' lists.
- **the-cap-counts-drawings.** A tick files no more drawings than the cap leaves; each facing is one drawing.
- **the-first-wish-of-each-run-goes-before-any-second.** No run's long list keeps another run waiting.
- **a-wish-is-filed-once.** A wish that the queue holds in any state is not filed by a later tick.
- **no-open-wish-says-so.** With none, the status says how many lists were read and that no wish is open.
- **a-list-without-its-json-is-named.** A run with only `art_wanted.md` stands by name in the status.
- **a-broken-list-stops-no-other.** A list or wish that cannot be read is named, and the others are filed.
- **a-fault-of-form-is-named.** `builder_wishes.py check FILE` gives each fault with its repair.
- **a-change-keeps-the-picture-it-changes.** A wish with `change_of` is drawn from that picture, in its own shape, as
  large as its cells need.
- **a-wish-for-a-new-outline-says-so-to-the-painter-and-to-the-check.** With `"outline": "new"` beside `change_of` the painter is not
  told to keep the silhouette, the check does not refuse the new one, and the drawing is delivered where it was painted.
- **a-plant-is-drawn-and-judged-by-its-own-text.** A wish for a plant carries the plant's description from the def that its
  texture path or its `def` field names, in the drawing order and in the judge's question. The text beats the words of the wish.
- **a-text-that-was-made-to-fit-the-picture-is-not-the-plant.** When a text pass rewrote the description
  (`outbox/text_pass.json`), the feeder takes the words from before the first rewrite.
- **a-plant-that-nobody-can-look-up-is-named-not-drawn.** The repair is the `def` field; `"def": "none"` says that the plant
  is new and has no text yet.

A builders step that fails makes the tick SUBMIT_FAILED, never NOTHING_OWED (tested in `selftest_idle_fill.py`).

## PROMISES of deliver

- **no-judge-is-no-verdict.** A picture that no judge answered for stays unjudged; the next call asks again.
- **a-refused-drawing-is-asked-for-again-with-the-words-of-the-judge.** At most `testing.art_eval.regen_rounds_before_escalate`
  drawings of one wish.
- **after-the-last-round-the-letter-says-refused.** With the last reason, and no picture.
- **a-drawing-that-failed-is-asked-for-again.** It counts as one round.
- **a-letter-waits-for-the-last-drawing-of-the-run.** An open wish and a refused one with a round left count as still out.
- **a-changed-picture-that-drifted-is-put-back-in-its-place.** The queue refuses a changed picture whose subject moved by a
  few pixels. Such a drawing is scaled and moved to the old subject's box and judged; one of another shape is judged as drawn.
- **a-run-gets-one-letter.** One page and one folder, with each file's size, facing and place.
- **a-picture-is-delivered-once.** The page is written after the pictures, so a page means that all is there.

## Why the plant's own text stands in the order

The maulith is a curtain of leaves. Its first redraw order held only a flat placeholder disc and the words "match its anatomy,
limb count", so the painter invented a beast. A text pass then changed the description to fit that picture, and a wish asked
for a better lump. Each step was right about the step before it, and nobody read the plant's own text. `fill_queue.py` refuses
a plant's order with no text for the same reason.

## LIMITS

- A wish taken out of its list after it was filed is drawn and not delivered.
- `art_wanted.md` is not read as wishes: free text says too little to draw, and a program cannot tell which lines are open.
- The judge sees a picture on plain sand, never in the game.
- `deliver` runs before each tick of `rm-artpipe-idle-fill` (each half hour), so a letter can be half an hour late.
