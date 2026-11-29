# RIMMANDRAKE_FILL_WORK_BUNDLES_MEDIAN_ONE_THREE_DAYS_RUNNING

## The reading of 2026-11-28, 4:50 PM PST (Shape run)

The owner asked: "Are we bundling work correctly now (larger than 2-4 per?)". The answer is: the review reads are
bundled, the work is not.

Measured on Archmagi's stores (`/mnt/d/ClaudeWork/rimmandrake/dispatcher/work_bundle/bundles` and the detached-run
records), last 24 h:

| what | count |
|---|---|
| runs that the Workshop Pipeline launched | 49 |
| tickets per run, median | 1 |
| runs of one ticket | 44 |
| of them: a lone Shape or fix run | 29 |
| of them: a lone blind machinery review (`RIMMANDRAKE_FILE_NEW_MACHINERY_REVIEW_<sha>_BLIND`) | 9 |
| of them: a work bundle of one member | 6 |
| review read bundles (`pipeline:read-*`) | 3, of 5 to 14 members |
| hand launches by the BENCH seat (the Conductor), each one ticket | 33 |

With the SteveDesktop runs that Archmagi's store holds only as markers (the new `run_size` line, 4:54 PM PST): 79
runs, median 1, 60 of one ticket; without the 17 review reads, 62 runs, median 1.

The size line on the page read "median 5" at the same time, because it counted only the bundle records that ended,
and most ended bundles are review reads. A lone lane run is not a bundle record, so the line did not count it. The
page now has a second line, `run_size` (promise the-page-counts-every-lane-run in
`design/specs/2026-11-22-non-mod-pipeline-section/boundary.md`), that counts every lane run.

The replay (`design/specs/2026-11-24-work-bundles/boundary.md`, the `shape_by_home` table) shows that every rule of one
system per bundle reads median 1 on Nov 25, 26 and 27: each home gets about one ticket a day. The design rule "Tickets
of two systems are never in one bundle" (`design/specs/2026-11-24-work-bundles/design.md` section 5) forbids the only
lever that raises the median for work.

## The choice for the Conductor (part work_runs_carry_three)

- (a) A pipeline bundle takes the small ready tickets of several pipeline homes after the hold time. This gives fewer
  launches, but no shared reading of one system. It changes the design rule above.
- (b) Fold the blind machinery reviews into one review bundle, as the reader tickets are folded. This reverses
  `cb9c515b7a` ("A blind review must start in its own run"). It saves about 8 runs a day, and the median stays 1.
- (c) Keep the rule, and tell the owner that work bundles stay at 1 ticket because of the ticket mix.

## The Conductor's hand launches (part conductor_hand_launches_by_home)

Among the 33 hand launches of the last 24 h: 4 facings tickets of one art home
(`RIMMANDRAKE_INSTALL_THREE_FACING_SETS_HE_PICKED_BY_CARD`, `RIMMANDRAKE_REDRAW_FACINGS_FROM_CANON_AND_SHOW_CANON_BESIDE`,
`RIMMANDRAKE_RESEAT_PICKED_FACINGS_THAT_HOP_ON_TURN`, `RIMMANDRAKE_BUILD_PICK_SHEET_CAPPED_FACINGS_HE_ASKED_FOR_PNG`),
and 4 launches of `RIMMANDRAKE_RESTART_QUIET_FILE_SCAN_3580_NEVER_READ`.

## The pick, taken by the Shape run (delegated: evidence-for-ask)

The wait gate refused a wait on the Conductor for this choice ("A call of the Conductor is not one of the five acts:
when you know the answers, the choice is yours"). The run took (b) and (c):

- (b) is built at `fe82c4c088`: a blind machinery review has the home `pipeline:read-machinery`, the ready reviews start
  as one bundle (held like the reader bundles), and the bundle brief carries each review's whole blind brief. Promise
  the-reviews-of-a-day-fold-into-one-bundle in `design/specs/2026-11-28-new-machinery-review/boundary.md`.
- (c): the rule "Tickets of two systems are never in one bundle" stays. No measurement shows that a bundle of
  unrelated homes saves anything: the savings that the design measured came from one system read once. Work runs stay
  at about 1 ticket because each home gets about one ticket a day. The page now says this in figures (`run_size`,
  `390f0c0bba`), so the owner reads the work median beside the review reads. The lever for the work is fewer tickets
  per home (the filing gate), not a wider bundle.
- (a) is not built. It changes the owner's design rule of 2026-11-24 and has no measured saving.

Part 3 (the Conductor's hand launches): a rule line in `src/RimMandrake/rimflow/roles/conductor.md`, "Launch the hand
work of one home as one work bundle" (`./pipe bundle <ID>...`).
