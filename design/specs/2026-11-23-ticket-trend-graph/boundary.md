# BOUNDARY: the graph of tickets by hour on MATURATION_NOW, Design Version 0.1.0

Code: `src/RimMandrake/Utils/maturation_trend.py` (all of it, `lane_group` included), `maturation_nonmod.page_class` and `work_groups`, and its calls in `src/RimMandrake/Utils/maturation_now.py`
(`trend`, `build`, `phone_trend`). Tests: `src/RimMandrake/Utils/selftest_maturation_trend.py` (each promise below has a
test of its name). Item: `RIMMANDRAKE_REDRAW_NONMOD_PAGE_HALF_SLEEK_SUMMARY_NOT_LOG_BARF`. The owner, 2026-11-23: *"of
the tickets NOT held (due to staleness, old mods, etc), not many are waiting, being worked, and have been completed as a
function of hour for the past five days would be a great start. ... waiting(mod), waiting(non-mod), opened(mod),
opened(non-mod), closed(mod), closed(non-mod)"*.

## ACCEPTS

- **the-ledger.** The events of `model.read()`, folded by `model.replay` with its `observe` call; or nothing.
- **the-run-records.** The detached-run records (`item`, `at`, `ended`, `status`, `live_state`), or nothing.
- **the-hold-list.** `mod_owner_hold.load()`, as it stands now: his owner holds and every live `pipe off <Mod>` (a
  Temporary Stop or a standing hold). Nothing starts a ticket on such a mod by program. It is used for all five days.
- **the-mods.** The mods on the page, and every mod folder with an About.xml (`src/*/*/About/About.xml`).

## DOES NOT SURVIVE

- **a-hold-that-changed-in-the-window.** Today's hold list is applied to every hour, so a mod held or lifted inside the
  five days shows no step.
- **an-old-mod-named-in-other-words.** An old mod is known by its whole folder name in a ticket's id or title. A ticket
  that names it in other words counts as non-mod work.
- **a-class-that-changed-in-the-window.** A ticket's class is read once, from its state now, and used for all five days.
  A ticket re-homed into a mod this week shows as mod work in every hour before the re-homing too.
- **a-closed-ticket's-prose.** The prose of a closed ticket lies in `items/closed/`, which `mod_work` does not read. A
  closed ticket is placed in a mod by its home, title and check only.
- **a-lane-reading-that-changed-in-the-window.** The lane's newest tick (its rows, and `list_dispatch._game_paused` for
  a ticket it lists not) is applied to every hour, as the hold list is: a ticket paused or stopped by a hand only today
  is left out of the earlier hours too. A ticket that `_game_paused` could not read counts as waiting.
- **an-event-written-late.** An event carries the time of its writer's clock. A clone that lands its events late moves
  an earlier hour on the next build.

## PROMISES

- **hours-of-five-days.** 120 whole clock hours and the hour in progress, each with its own reading.
- **stocks-and-flows-by-replay.** Waiting is read at the end of each hour; opened and closed count the tickets that
  became open (filed, spawned or reopened) or stopped being open (done, dropped, superseded) in that hour. With nothing
  stale or parked, waiting of both classes plus being worked moves by exactly opened minus closed of both classes; with
  nothing worked either, each class's waiting does (a worked ticket does not wait: `worked-is-run-or-lease`). An event
  after now is not counted.
- **left-out-tickets-are-named-and-counted.** A ticket is left out when it is on a mod he holds or has stopped, on an old mod, for a
  later version, parked (a wait not come, or a block whose blocker is still open or that names none), or stale (not
  filed, taken up, run or given a check, wait or block in `STALE_DAYS`). The first that is true is its group. A note,
  a re-homing or a program's re-check does not make a ticket fresh. The page prints each group with its count, and how
  many opened and closed events fell on left-out tickets and are not drawn. A ticket filed and parked at once is opened.
- **waiting-counts-only-what-could-start-now.** Three more groups leave a ticket out, after the five above: game work
  held by the owner's game work pause (`paused`), the Conductor's own (`owed`: `list_shape.own_by_kind` reads it so: its
  kind is `owed`, or it is a direct line marked `mine` or `taken` by a run, which no lane starts), and a stop that only a hand ends (`handstop`: the lane row reads `chain_stop`, `close_refused` or
  `adopt_too_heavy`). The lane's own row decides where the newest tick has one (`off` with the game pause's words is
  paused; any other row is not), so the graph and `list_dispatch.py status` cannot disagree; for a ticket the tick
  does not list, `list_dispatch._game_paused` (the one rule) reads it. No lane reading given: only `owed` applies. The
  page passes the rows that the non-mod block reads (`maturation_now.trend`, `lane_rows`). Why: on 2026-11-28 7:45 PM
  PST the graph counted 40 waiting non-mod tickets, of which 13 the pause held, 4 were owed items and 2 were hand
  stops (item RIMMANDRAKE_LOAD_IDLE_MACHINES_FORTY_TICKETS_WAIT_STEVEDESKTOP_RUNS_NOTHING). Cost: at most one
  `_game_paused` per ticket that reaches the lane groups (memoised), from the single fold's final items. Tested by
  `t_waiting_counts_only_what_could_start_now` and `t_a_ticket_its_filer_owns_does_not_wait`
  (2026-12-16 6:35 PM PST: 37 of the 47 non-mod tickets this line counted were Conductor direct lines marked `mine`;
  item RIMMANDRAKE_SORT_THE_OLD_TICKETS_THE_WORKSHOP_PAGE_COUNTS_AS).
- **mod-by-the-page-rule-and-unclassed-counted.** Mod or non-mod is `maturation_nonmod.page_class`, the page's one
  rule, which the non-mod block also calls: `classify` (the id or title names a mod on the page, or a mod stage's run
  recorded its mod), then `mod_work` (its home is `mod:<folder>`, or every repo path it names is inside one mod's
  folder). Each ticket gets one class, from its state now. A ticket that `mod_work` places in a mod that is not on the
  page is left out as on an old mod. A ticket it cannot class is in no line, and is counted.
- **one-ticket-one-class-in-graph-and-block.** A ticket that the non-mod block counts is a non-mod ticket in the graph,
  and a ticket that the block leaves out as one mod's work is a mod ticket in the graph. The owner, 2026-11-28: "Sorry,
  but I still see "mod 44, non-mod 44" on the Tickets by hour graph. That means there are 44 non-mod tickets waiting.
  That seems different than your assessment that they're waiting mod work." Item
  RIMMANDRAKE_SPLIT_GRAPH_WAITING_COUNT_STILL_READS_FORTY_FOUR. Tested by `t_one_ticket_one_class_in_graph_and_block`.
- **waiting-non-mod-count-shows-its-split.** Under the headline, the graph's count of waiting non-mod tickets is split
  by the block's groups (`maturation_nonmod.work_groups`), in the block's order, each group with its count and its
  label: how many are ready to start now and why each of the others has not started. The counts of the split sum to
  the count. A waiting ticket in no group of the block is counted under its own words. With no groups read, the split
  reads UNMEASURED. Tested by `t_waiting_non_mod_count_shows_its_split`.
- **graph-says-what-it-leaves-out-of-the-block.** Beside the split, one sentence: the block counts N open non-mod
  tickets, the line holds W of them, and the graph leaves out the rest, with the count of each reason (being worked,
  and each left-out group), and how many of those left out are ready to start now, so the headline's ready count and
  the split's agree in words. A ticket that one counts and the other does not see is counted as a disagreement. Tested by
  `t_graph_says_what_it_leaves_out_of_the_block`.
- **worked-is-run-or-lease.** A ticket is being worked at the end of an hour when a run was live on it or its lease was.
  A worked ticket does not wait. With no run records, being worked reads UNMEASURED.
- **replay-matches-the-ledger.** The open tickets at the end of the replay are the ledger's open tickets: waiting, worked,
  left out and not classed add up to them. A mismatch is counted and printed.
- **headline-never-reads-as-ready.** The headline names what the waiting count is: open tickets that nobody is on and
  that are not left out. It never calls that count work to do. When the page gives it the Workshop Pipeline's count of
  tickets ready to start now (`d["ready"]`, from `maturation_nonmod.work_groups`), the headline leads with that count
  and its tick time; an unread count reads UNMEASURED. The owner, 2026-11-28: "Apparently there are 48 non-mod tickets
  still to work, yet SteveDesktop says it has no non-mod work to do... fix the form." Item
  RIMMANDRAKE_SHOW_NONMOD_COUNT_BY_STATE_FORTY_EIGHT_READ_WORKABLE. Tested by `t_headline_never_reads_as_ready`.
- **graph-is-one-line-with-six-series.** The section is one line of HTML (Typora) with one SVG: waiting in one panel, a
  thin panel for being worked, and one panel per class with opened above zero and closed below it, on one shared scale
  and one time axis. No mark lies off the graph. Same inputs, same graph.
- **four-answers-differ.** No ledger reads COULD NOT LOOK with the cause; a build that raises reads FAILED with the cause;
  neither draws a graph. A measured zero draws a graph that says 0. An unread run record reads UNMEASURED.
- **lane-reads-each-shared-setting-once.** One `hours()` call reads the game work pause setting and the mod folder list
  once for all the tickets that the lane tick lists not, and a failed read is met the same way by each ticket. Waste read
  60 measured 741 reads of each on the ledger of 2026-12-16, and they took about 3 s of a 5.9 s call. Tested by
  `t_lane_reads_each_shared_setting_once`.
- **hours-folds-the-ledger-once-and-classes-only-window-tickets.** One `hours()` call folds the ledger once (not twice)
  and calls `classify_item` only for tickets active in the five-day window (open at any bin end, open at now, or opened
  or closed inside the window), producing the same reading. Measured on the ledger of 2026-12-16 (119,675 events, 13,512
  items): 1 fold instead of 2 and 1,599 `classify_item` calls instead of 13,512 (3.87 s down to 1.92 s). Tested by
  `t_hours_folds_the_ledger_once_and_classes_only_window_tickets`.

## LIMITS

- **120 hours**, his words ("the past five days").
- **7 days to stale (`STALE_DAYS`).** Danger: the old backlog hides the week's change. Evidence: on 2026-11-23 over 600
  of the 1,174 open non-mod tickets had no act in seven days.

## LIFE CYCLES

- **a page build:** `gather` reads the ledger and the run records once → `trend` folds the ledger once hour by hour, then
  classes only the tickets active in the five-day window from their final state (`page_classifier`) → `block` and
  `phone_trend` draw one list of primitives (`ops`).
