# BOUNDARY: one batch-fix run takes the whole open set before an in-game counted pass

Code: `open_fix_set`, `look_unresolved`, `batch_fix_text`, the end of `ingame_facts` and the `fix` branch of
`gate_step` in `src/RimMandrake/rimflow/maturation.py`; the early rows of the newest visit in `_visit_rows` of
`src/RimMandrake/rimflow/build_match.py` (with `early_after` in `read_ingame_exit`); the `fix` branch of
`decide_ingame` (with the start beside a live driver) and the exit-not-met need in `src/RimMandrake/rimflow/maturation_dispatch.py`; the `batch_fix` steward,
`fix_items` of a road back from in_game, its fixer brief and its booking in
`src/RimMandrake/rimflow/maturation_autonomy.py`; the `resolve` command of `src/RimMandrake/rimflow/early_look.py`;
the run reasons of `ingame_to_run` (`maturation.py`) and `to_run_text` in `src/RimMandrake/rimflow/control.py`
(`./pipe why <Mod>`).
Order: the owner, 2026-12-05, by the Conductor's brief (no ticket): "Why can't we gather more than one fault, then sit
and fix them ALL at the same time before the next judging?" Recorded with `--per-ruling
CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`.
Ruling changed: `design/RimMandrake/standing_rulings.md` §The opportunistic early look (2026-12-05 bullet).
Each promise has a test of its name in `src/RimMandrake/rimflow/selftest_batch_fix.py`.

## ACCEPTS (the only inputs this is built for)

- **the-stage-record.** `version/stage_record.json`, `version/in_game/visit_N/` and `version/test_table.json` as
  `maturation.py` writes them.
- **the-early-look-record.** `version/early_look.json` as `early_look.py` writes it (`looked`, `faults`, `resolved`): each open fault is one item of the open set.
- **the-ledger.** The open items of the ledger as `rimflow` projects them; a mod's own items are the ones its visit
  steward filed (`ROUTE`/`CONFIRM`/`COMPLETE`/`FIX` names that carry the mod) or that a visit's rows cite.

## DOES NOT SURVIVE (not promised)

- **a-scene-edited-since-its-last-green-run.** It does not hold the counted pass: the visit reruns that scene itself,
  and holding on it would deadlock (no run could turn it green). `build_match.py check <Mod>` names it to run.
- **an-owner-only-ticket.** An open item whose need is the owner is listed in the open set but holds nothing: no run
  can close it.
- **a-game-only-ticket.** An open item whose need is the live game (`game-up` or `bridge`) is listed in the open set
  but holds nothing: the batch fix is an offline run that may take no game, so it cannot close the item, and the
  visit's driver carries it (promise a-game-only-ticket-goes-to-the-visit).
- **an-item-that-names-no-mod.** A ledger item that neither carries the mod's name nor is cited by its rows is not
  in its open set.

## PROMISES (each one is owed a test of the same name)

- **an-empty-open-set-lets-the-visit-run.** No open source: owed stays "run".
- **an-unresolved-look-holds-the-counted-pass.** His early-look words with no resolve after them: owed "fix".
- **a-ready-or-skipped-look-holds-nothing.** A ready save or a skip adds no blocking item.
- **an-open-fix-ticket-holds-the-counted-pass.** An open fix item of the mod's own visit holds the pass.
- **a-game-only-ticket-goes-to-the-visit.** An open item of the mod's visit that needs the live game is listed and
  holds nothing, and an offline item beside it still holds (DirectSun visit 2, 2026-12-12: the batch fix was
  launched on a game-up item that only the visit could close).
- **a-cited-old-item-holds.** An open item that a visit's row cites holds, whatever its name.
- **an-owed-fresh-read-holds-only-the-pass-tag.** A fix whose fresh read is owed stays visible in the open set but holds only the version pass tag. The next visit runs (lean live visits, Part F).
- **an-unreadable-source-holds.** A source that cannot be read holds the pass and is named.
- **a-later-early-row-counts-for-the-newest-visit.** A row run early for a later visit counts for the newest visit,
  across versions and games.
- **an-open-visits-newer-row-outranks-an-older-early-row.** While the newest visit is open, its own rows and the rows
  run early for a later visit are read in the order they were recorded (`at`), for the visit's exit and for the latest
  visit's reading alike: an early row made before the driver's newer row never outranks it. A row with no readable
  `at` leaves the old order.
- **an-older-early-row-never-asks-the-next-visits-block-to-list-the-check.** A check whose newest row is the earlier
  visit's PASS, recorded after every early row stamped for the next visit, is carried into that visit like an untouched
  check: the next visit's Exit block need not list it.
- **a-closed-visits-newer-row-keeps-outranking-an-older-early-row.** After that visit closes (Stage 7) or the next visit
  opens, its own newer rows keep outranking an older early row stamped `before_visit` for a later visit (while a
  genuinely newer early row still wins), and a pre-visit early row alone never opens the next visit's `builder_rows`
  exit or hides the earlier visit's newer PASS in `read_ingame_exit`. A row with no readable `at` leaves the old order.
- **a-met-exit-waits-on-the-open-set.** A met exit with an open set owes "fix", not the next stage.
- **dispatch-batch-fix-launches-no-visit.** Owed "fix": Dispatch puts `batch_fix` and launches no live visit.
- **a-look-fault-beside-a-live-driver-starts-the-fix.** While the visit's in-game driver is live and the open set
  holds an early-look fault, the Dispatch puts `batch_fix` at once, beside the driver (his card of 10:55 PM PST
  2026-12-04, "Same-day fix, no hold"; item `RIMMANDRAKE_START_EARLY_LOOK_FAULT_FIX_THE_SAME_DAY_NO_HOLD`). Its need
  says not to deploy or take the driver's game. The driver's pass goes on. A look with no fault, an open ticket alone,
  and a run other than a driver already live on the mod start nothing more.
- **dispatch-exit-not-met-names-the-open-set.** An exit not met names the open set in its need, so the road back's
  one fixer takes it too.
- **batch-fix-steward-kind-and-name.** The steward launches one run of kind `batch_fix`, item
  `RIMMANDRAKE_FIX_<MOD>_OPEN_SET_BEFORE_VISIT_<N>`. A later batch fix before the same visit drops `SET` to fit the
  grammar: `RIMMANDRAKE_FIX_<MOD>_OPEN_BEFORE_VISIT_<N>_RUN_<K>`.
- **road-back-from-in-game-one-fixer-takes-all.** A road back from in_game with several items gives one fixer all of
  them.
- **one-fixer-books-every-item.** That one run is booked to each item it takes.
- **resolve-records-the-fix.** `early_look.py resolve <Mod> --sha --why` records the fix; it refuses when he has not
  looked with words.
- **the-gate-names-the-open-set.** The gate's NEXT line names the batch-fix item and each open source.
- **pipe-why-names-each-scene-and-its-reason.** After a fix, the visit runs only the scenes the change touches, and
  `./pipe why <Mod>` names each scene it runs with its reason (the changed files it reads, no earlier row, a last row
  that is not a PASS, an unreadable relation, a recorded unrun, a changed mod list); a scene that keeps its PASS is not
  named as a run.
