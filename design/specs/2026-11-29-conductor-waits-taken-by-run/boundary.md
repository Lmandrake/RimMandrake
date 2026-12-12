# Boundary: a dated wait that names the Conductor is taken by a run

Item: `RIMMANDRAKE_TAKE_CONDUCTOR_WAITS_BY_RUN_NOT_PARK_ON_ONE_WINDOW`.

Code: `src/RimMandrake/rimflow/list_dispatch.py` (the `take` row and `TAKE`), `src/RimMandrake/rimflow/owed.py`
(`names_conductor`, `window_act`, `take_late`, `take_check_main`), `src/RimMandrake/rimflow/take_check.py` (the item's
outcome check), `src/RimMandrake/rimflow/model.py` (the `wait_at`
and `window_note` fields of an item), `src/RimMandrake/rimflow/reconcile.py` (`assess`).
Tests: `selftest_conductor_waits_taken.py` (registered in `boundary_pages.d`) runs, for each promise, the case of the
same name in `selftest_list_dispatch.py`, `selftest_owed_view.py` or `selftest_reconcile_check_decides.py`.

## Why

The Conductor's wake of 2026-11-28 11:35 PM PST counted 17 dated waits whose reason names the Conductor window ("the
Conductor reads", "decides", "brings it to the owner"), and 7 doing items that waited for a hand `rimflow reconcile`
verdict. Measured on 2026-11-29 at 12:45 AM PST against the lane's reading:

- An item with no outcome check that is not due for Shape gets no lane row, or the row `no_effect`. An old item whose
  wait passed reads `reshape`. So when the date passes, no run starts. The item sits in the owed view's `YOURS BY A WAIT`
  list until the window acts.
- 2 of the 16 waits that the view lists match only by accident: "nothing waits for the Conductor" and "runs and the
  Conductor made the 11 parks".
- 37 doing items have commits that no `reconcile` event judged. Neither `list_dispatch.py` nor `maturation_dispatch.py`
  reads a reconcile verdict, so no lane waits for one. But `rimflow next` offers each of these items to a window as
  "RECONCILE", in place of the work, and 20 of the 37 carry an outcome check that already decides when they are done.

A stage that needs the Conductor window is a pipeline defect (CLAUDE.md, Mods keep their own state). The Evidence-for-Ask
rule lets a run take the obvious answer. Only the window may do these acts: loosen a bar, do one of the owner's five acts
(the window carries the act to him), or lift a hold.

## Offline simulation: yes

The real `decide()`, `brief_text()` and `owed.view()` run against a fake ledger world and a fake clock in the selftests.
The live outcome check (`take_check.py`) reads the real ledger and the lane's real run records.

## ACCEPTS

- A replayed ledger world. An item's dated wait (`wait_until`, `wait_reason`) and when the wait was set (`wait_at`, the
  newest `wait` event). The newest note whose text starts `WINDOW ACT:` (`window_note`: its time and text).
- The lane's attempts per item (`list_dispatch/state.json`). A take run is an attempt of kind `take`.

## DOES NOT SURVIVE

- A reason that names the Conductor only in a way the matcher does not read as negated (for example "runs and the
  Conductor made the parks"). That reason gets one take run at its date. The take run rewrites the wait, so the cost is
  one run.
- A take run that sets a new date and names the Conductor again. The item comes back at the new date. Nothing counts
  how often this happens.
- A mod's ticket (`mod_work`). The lane never takes it, because the Maturation Pipeline works it. Its passed Conductor
  wait still turns `take_check.py` red, and stays in the owed view.

## PROMISES

- **a-passed-wait-that-names-the-conductor-gets-one-take-run.** On an item that is not mod work, a passed dated wait
  whose reason names the Conductor, with no `WINDOW ACT:` note since the wait was set, launches one Work run of kind
  `take` (opus). The run starts with or without an outcome check, on an old item that would read `reshape`, and on an
  item with an open Conductor route. An open block, an open predecessor, a hold, an `off` and every gate still stop it.
  A lane run launched since the date spends the offer, also one that an alarm clear moved under the item's `cleared`
  record: a done alarm item keeps its old passed wait, and a ring reopens it.
- **a-window-act-note-keeps-the-wait-for-the-window.** A `WINDOW ACT:` note written at or after the wait was set stops
  the take run. In the owed view's `YOURS BY A WAIT` block, that wait's line ends `[WINDOW ACT]`, and the block's head
  counts the window acts: they are the one card for the window. Every other line ends `[a run takes it]`.
- **a-negated-mention-is-not-a-conductor-wait.** "nothing waits for the Conductor", "nobody waits for the Conductor" and
  "not the Conductor" do not name the Conductor as the one who acts next.
- **the-take-brief-carries-evidence-for-ask.** The take run's brief cites
  `RIMMANDRAKE_ENACT_EVIDENCE_FOR_ASK_VERSION_ASKED_EVERY_TIME`. The brief names the window acts (a looser bar, the
  owner's five acts, a hold lift). It tells the run to write a `WINDOW ACT:` note only for one of these, and to take
  every other wait under the Evidence-for-Ask rule.
- **take-check-reads-red-on-a-passed-conductor-wait.** `take_check.py` exits 1 and names each open item that has a
  passed wait that names the Conductor, no `WINDOW ACT:` note since the wait, and no lane run since the date. It exits 0
  when there is none, and 2 when the ledger or the lane's run records cannot be read.
- **an-item-with-a-check-is-never-offered-as-reconcile.** `reconcile.assess` reads an item that carries an outcome check
  as `build`, never `reconcile`. The check decides whether the work is done. The commits stay listed on the assessment.

## LIMITS

None of its own. The take run uses the lane's `opus_cap_usd`, slots, account gate and `max_chain_depth`.
