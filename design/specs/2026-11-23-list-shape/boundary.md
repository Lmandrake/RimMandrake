# BOUNDARY: the Workshop Pipeline's ticket split (list_shape.py), Design Version 0.1.0

Code: `src/RimMandrake/rimflow/list_shape.py` (all of it), the ticket intake brief `src/RimMandrake/rimflow/roles/list_shape.md`,
the `shape` verb in `src/RimMandrake/rimflow/model.py` (`VERBS["shape"]`, its `_apply` branch, `Item.shape`,
`Item.shape_named`), `rimflow shape` in `src/RimMandrake/rimflow/cli.py` (`cmd_shape`), and the Shape lines of
`src/RimMandrake/rimflow/list_dispatch.py` (`gather`, `decide`, `execute`) and `list_dispatch.json` (`shape_*`).
Item: `RIMMANDRAKE_BUILD_SHAPE_STAGE_CHECK_TESTS_THE_NEED_NOT_PAPER`, step 4 of
`design/specs/2026-11-22-coordination-every-agent-must-use/plan.md` (§Shape). Why: on 2026-11-23 about 70 of 1,527 open
items carried an outcome check, so the lane could see only those; Shape is what gives the rest a check.
Each promise has a test of its name in `src/RimMandrake/rimflow/selftest_list_shape.py`. The plan's acceptance script
(`src/RimMandrake/rimflow/acceptance/step4_shape_accept.py`) checks the exit rule.

## How it works, in one paragraph

An open ticket without a check or route is due for Work intake when it is named (`rimflow shape <ID> --enter`),
or when it was filed at or after `shape_from`. A ticket of kind `owed` is its filer's act. Eligible older tickets
can join Work by home (see the [Work Bundle boundary](../2026-11-24-work-bundles/boundary.md)).
The work run reads each ticket against current code, then records its checks or routes with `rimflow shape`.
The ledger derives the ticket check from the parts. The same run works each part within its authority and tools.
The size field remains readable for existing splits and run history. See the
[Workshop intake boundary](../2026-12-01-workshop-intake/boundary.md).

## ACCEPTS (the only inputs this is built for)

- **an-open-item-with-no-check-and-no-route.** A ledger item that is not done, dropped or superseded, with no
  `Item.effect` and no routed part. Only these are due for Shape.
- **a-split-as-json.** `rimflow shape --parts` takes a JSON list of parts (or `@<path>` to a file of one).
  A part is `{"name", "effect" or null, "fooled_by" or null, "route" or null, "holds_why" optional}`; a route is
  `{"who": judge|owner|conductor|review, "ask", "resumes"}`.
- **a-check-in-the-step-1-forms.** Each part's check is a `list_effect` check (`path-has:`, `path-lacks:`, `cmd:`).

## DOES NOT SURVIVE (not promised)

- **a-check-that-tests-the-paper.** Whether a check tests the need is a judgement. The program counts only that a check
  exists and has its `fooled_by` line; a weak check (no line) is marked for the page and the weekly audit, never
  stopped. The weekly audit (plan step 5) reads what workers recorded.
- **a-route-that-is-answered.** Nothing reads a route's answer. The party that answers re-shapes the item (`rimflow
  shape` again, the route replaced by a check, or dropped); until then the item's check fails and the lane reads it
  as routed or failing.
- **a-second-shape-after-a-dated-wait.** A lane item with a check whose dated wait passed gets its second look as a Work
  run (`design/specs/2026-11-23-list-dispatch/boundary.md`, a-passed-wait-gets-one-second-look). An
  old item that nobody named reads `reshape`.
- **the-fresh-reader-of-pipeline-code.** A Work run that changes pipeline code owes one fresh reader (CLAUDE.md
  §Code is clean). The lane does not launch that reader.
- **old-items-with-no-home.** An item filed before `shape_from` with no home of its own (`item:`, `cause:`), or of a
  home whose class is off, never enters Shape by itself. It enters when someone names it.

## PROMISES (each one is owed a test of the same name)

- **an-item-filed-with-its-check-never-enters-shape.** `needs_shape_run` is False for an item with an outcome check,
  and the lane uses its recorded check.
- **a-routed-item-needs-no-shape-run.** An item with a full route waits for its answer; the lane reads it `routed`, with
  who holds it, what is asked and what resumes it, and launches nothing. This holds also when the item has a failing
  check beside the routed part: no Work run is launched until the party that answers re-shapes it.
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
  `Item.effect` to the derived check (None when all parts are routed). `--enter` replays into `Item.shape_named`. No
  stage keeps a store of its own.
- **enter-names-a-checked-item-for-its-second-look.** `rimflow shape <ID> --enter` on an item with an outcome check and
  no route writes the naming and says so; the lane reads it as the item's one second look, retaining its check. A routed item stays refused and nothing is written. Before 2026-11-27, `--enter` refused every
  checked item, while the lane's `reshape` row asked for exactly that `--enter`.
- **old-items-enter-only-when-named.** An open item with no check and no route is due for Work intake through this rule only when it is named, or it was filed at or after `shape_from`. Each reading says why in words.
- **a-new-ticket-is-due-at-the-first-tick.** A ticket filed at or after `shape_from` with no check, no route and no
  shaped split is due at the first tick after its filing, whoever filed it: `list_shape.due` reads due 5 minutes after
  the filing, and the lane admits it to Work on that tick when its gates allow. Why: the 24-hour
  wait that stood here (`shape_grace_h`) held five tickets a day on 2026-11-28 with both machines idle, and the owner
  ordered it gone on 2026-11-29 ("No pauses on crap like that."). The danger that the wait guarded (a lane run on a
  ticket that its filer is about to close or to work itself) is guarded by state: a ticket of kind `owed` (next
  promise), a live lease or a live run on it, a wait ahead, a block, a route and `pipe off` each keep it out.
- **an-owed-ticket-is-never-due.** A ticket of kind `owed` is its filer's own act (`owed.py`). It is never due for Shape,
  never admitted through the old-home path, never a member of a bundle, and the lane launches no run on it: its row reads
  `owed`. Why: the Conductor files an owed act to do it himself, and a lane run on it is the spent run that the old
  wait guarded.
- **his-own-job-is-never-the-lanes.** A ticket filed for OWNER that needs `owner` is a job that the user does himself
  (`list_shape.his_own_job`). It is never due for Shape, never a member of a bundle, and the lane launches no run on it:
  its row reads `owed`. One of the two fields alone holds nothing, and a direct line keeps its own mark. `rimflow needs
  <ID> --to offline` hands the job to an agent. Why: on 2026-12-22 the user said of
  RIMMANDRAKE_BUILD_PLANET_WIND_MODEL_BY_HIS_OWN_HAND that he does it himself and that it is only to be ticketed, and
  the lane launched a work bundle on it at its first tick. Test: `t_his_own_job_is_never_the_lanes`.
- **a-kept-promise-that-owes-a-guard-enters-shape.** An item that an outage reopened from a close (`live_from`), whose
  live promise holds again (no `live_broken`), and that stays open only because it owes a guard (`model.guard_owed`;
  `kept` leaves such a fix open), is due for Work intake at once, whatever its filing time, while it is `ready` or `proposed`
  (`guard_return`). Why: no other route starts it: the alarm routes act on a broken promise, it has no check, and an
  item filed before `shape_from` enters only when named. Measured 2026-11-28: OPS_SCRATCH_EXPIRY_RESTORE_YAQA,
  OPS_SCRATCH_OUTSIDE_CAP_DRAIN_CLCI_TBVP and RIMMANDRAKE_FILL_BOTH_STEVEDESKTOP_GAMES_HE_SAYS_IT_HOLDS_TWO sat `ready`
  from Nov 19 to 25 with nothing started (item RIMMANDRAKE_LOAD_IDLE_MACHINES_FORTY_TICKETS_WAIT_STEVEDESKTOP_RUNS_NOTHING).
  A promise still broken, a guard recorded since the last death, no promise, or a started repair: not due by this rule.
- **a-named-item-of-an-onboard-home-joins-its-onboarding-run.** A due item can lead or join its home's Work Bundle.
  Its ready old peers join when the home class allows them. A live bundle holds another launch of the same home.
- **a-naming-can-be-taken-off.** `rimflow shape <ID> --leave` takes the naming off an item: the item is due again only by
  its age, or when someone names it again. It keeps the item's split and check. On an item that is not named it writes
  nothing and says so. Why: on 2026-11-23 the old-ticket sort named 80 old items, and the owner stopped the sort.
- **the-lane-launches-a-shape-run-through-every-gate.** The due item reads `launch` with the Work brief and intake
  steps. Disabled, paused, `pipe off`, owner hold, claim, wait, account, chain, slots and pool gates still apply.
- **a-shape-run-that-left-neither-check-nor-route-is-stopped.** A Work attempt that ends without a check, route or
  next act reads `stopped`. A `LEFT OPEN:` note may permit the next Work attempt within the normal run count.
- **a-large-shape-run-is-not-a-work-run.** Historical attempts of kind `shape` that recorded a `large` split do not
  spend a Work attempt. Historical `small` attempts and new Work attempts do.
- **a-due-item-enters-shape-when-its-adoption-cannot-happen.** A due ticket whose script cannot be adopted enters
  Work with intake. Usable scripts are adopted first. A ticket that is not due reports the failed adoption.
- **a-passed-wait-never-keeps-a-due-item-out-of-shape.** When a dated wait passes on a due ticket, Work starts
  with intake if the other run gates pass.
- **a-reshape-by-another-party-starts-the-run-count-again.** When a party that is no run of this item writes its split
  (the answer to a route, or the hand shape that a stop asks for), the runs launched before that split are not counted:
  Work run 1 launches. A split that a run of this item writes starts nothing again.
- **status-lists-every-item-due-for-shape.** `list_shape.py status` with no ids lists each open item that is shaped, named
  or due, by age too.
- **the-shape-brief-asks-for-the-need.** The brief names the item, the worth-the-touch test, the four routes, the
  `fooled_by` line, the current-code filter, and the `rimflow shape` command.
- **a-helper-shape-of-a-homeless-item-needs-its-home-while-game-work-is-paused.** In a helper run (`RM_ROLE_UNIT`)
  while `game_work_pause.on` is true, `rimflow shape --parts` of an item with no home writes nothing, and its refusal
  names the `rimflow home` line that repairs it (`list_shape.home_first`). An item with a home, the pause off or no
  pause key, and a hand shape (no role unit) pass. A pause that cannot be read refuses with the same repair.
- **each-limit-names-its-danger.** `shape_from` in `list_dispatch.json` has a `_shape_from_doc` that names the danger
  it guards. No `shape_grace_h` key is set, in the file or as a default in code.

Later lists beside this page: `polish.md`.
