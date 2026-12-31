# BOUNDARY: one hold keeps every drawing that repaints the base game's own art from the painter, Design Version 0.1.0

Line: `RIMMANDRAKE_HOLD_EVERY_VANILLA_REPAINT_DRAWING_FROM_CODEX`, written 2026-12-31. The user, that day: "Please make sure we're not burning up CODEX again
this time on the vanilla regeneration without talking about art styles and things first, ok?" The repaint had spent 21 points of a Codex week in one night.

Code: `src/RimMandrake/Utils/artpipe/vanilla_hold.py`. Tests: `src/RimMandrake/Utils/artpipe/selftest_vanilla_hold.py`, each `t_` function one promise by name.
The doors that ask it: `src/RimMandrake/Utils/repaint/vanilla_repaint.py`, `src/RimMandrake/Utils/repaint/looks.py` and `src/RimMandrake/Utils/clothes/orders.py`;
their promises stand on their own pages and are tested there. `src/RimMandrake/Utils/repaint/repaint_mod.py` orders no drawing: it builds the mod from what has passed.

## ACCEPTS

- The switch `art:vanilla` of the control store. `./pipe why art:vanilla` reads it; `./pipe on art:vanilla --why "..."` lifts it.
- A job file of the art queue. It is a repaint when its name begins with `vrp_` or `bbl_`, or with `clothes_` and it carries the item of the game's garments.
  A new door that repaints the base game's art adds its names in `vanilla_hold.py`.

## PROMISES

- **one-command-holds-and-one-lifts.** The switch is a standing hold: `./pipe show` prints it with its rule, and it never ages out.
- **a-held-job-is-not-drawn-and-an-own-job-is.** The art daemon leaves a held job in `pending/` and draws the others. Its log says how many wait and how
  to lift the hold.
- **a-running-daemon-obeys-the-next-word.** The hold and the lift count at the next claim, with no restart.
- **a-store-that-cannot-be-read-holds-the-repaints-alone.** Our own drawings go on.
- **held-jobs-do-not-fill-the-queue.** The feeders, the stall alarm (`ops_watch.py`) and the job watcher (`job_watch.py`) do not count a held job as one that
  waits for a painter.

## RETURNS

- `why()`: the reason, or None. `refuse()`: ends a door's order. `drawable(jobs)`: the jobs that may be drawn. `in_flight(root)`: the size of the queue.

## NOT PROMISED

- That a drawing which a painter already has is stopped. It is finished, and its judge's second round waits.
