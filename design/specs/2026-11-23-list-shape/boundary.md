# BOUNDARY: the split of a ticket (list_shape.py), Design Version 0.2.0

Code: `src/RimMandrake/rimflow/list_shape.py` (all of it), the `shape` verb in `src/RimMandrake/rimflow/model.py`
(`VERBS["shape"]`, its `_apply` branch, `Item.shape`) and `rimflow shape` in `src/RimMandrake/rimflow/cli.py` (`cmd_shape`).
Each promise has a test of its name in `src/RimMandrake/rimflow/selftest_list_shape.py`. No program starts a run for a
ticket: the run that works a ticket records its checks or routes, and `ticket_close.py` closes the ticket when they hold.

## ACCEPTS (the only inputs this is built for)

- **an-open-item-with-no-check-and-no-route.** A ledger item that is not done, dropped or superseded, with no
  `Item.effect` and no routed part.
- **a-split-as-json.** `rimflow shape --parts` takes a JSON list of parts (or `@<path>` to a file of one).
  A part is `{"name", "effect" or null, "fooled_by" or null, "route" or null, "holds_why" optional}`; a route is
  `{"who": judge|owner|conductor|review, "ask", "resumes"}`.
- **a-check-in-the-step-1-forms.** Each part's check is a `list_effect` check (`path-has:`, `path-lacks:`, `cmd:`).

## DOES NOT SURVIVE (not promised)

- **a-check-that-tests-the-paper.** Whether a check tests the need is a judgement. The program counts only that a check
  exists and has its `fooled_by` line; a weak check (no line) is marked, never
  stopped.
- **a-route-that-is-answered.** Nothing reads a route's answer. The party that answers re-shapes the item (`rimflow
  shape` again, the route replaced by a check, or dropped); until then the item's check fails.

## PROMISES (each one is owed a test of the same name)

- **shaped-means-every-part-has-a-check-or-a-full-route.** `shaped(parts)["shaped"]` is True only when there is at least
  one part and each part has an outcome check a program can read, or a route with a known `who` and a non-empty `ask`
  and `resumes`. Every other part is named in `unshaped`.
- **weak-is-a-mark-never-a-stop.** A part with a check and no `fooled_by` line is named in `weak`; `shaped` stays True.
  The `rimflow shape` write prints the weak parts and writes the event.
- **the-shape-write-refuses-an-unshaped-split-and-names-the-repair.** `rimflow shape --parts` with an unshaped part, an
  unreadable list, or a check that the step-1 gate refuses writes nothing and exits non-zero. Its message names each
  part and the repair, so the same run repairs it and writes again.
- **each-check-part-is-seen-failing.** Each part's check passes the step-1 gate (`list_effect.attach_gate`): seen
  failing now or at filing, or a `holds_why` beside it. A vacuous check is refused.
- **the-item-check-covers-every-part.** The write gives the item one outcome check: the part's own check when the item
  has one part and it has a check; else `cmd:python3 src/RimMandrake/rimflow/list_shape.py holds <ID>`, which exits 0
  only when every part's check holds. A routed part never holds, so a routed part keeps the item open. An item whose
  parts are all routed gets no check.
- **holds-keeps-fails-apart-from-could-not-look.** `list_shape.py holds <ID>` exits 0 when every part holds, 1 when one
  fails or is routed, 2 when a part's check is unmeasured and none fails, or when the ledger or the item's parts
  cannot be read. It never exits 0 on an item with no parts.
- **the-ledger-carries-the-shape.** A `shape` event replays into `Item.shape` (parts, size, when, who) and sets
  `Item.effect` to the derived check (None when all parts are routed). An old
  `--enter` line replays into `Item.shape_named`.

Later lists beside this page: `polish.md`.
