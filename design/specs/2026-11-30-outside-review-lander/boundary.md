# Boundary: the outside reviewer's branches land by a program

Code: `src/RimMandrake/rimflow/outside_review_lander.py`. Unit: `src/RimMandrake/Utils/systemd/rm-outside-review-land.{service,timer}`.
Tests: each promise has a test of its name in `src/RimMandrake/rimflow/selftest_outside_review_lander.py`. Item:
`RIMMANDRAKE_LAND_OUTSIDE_REVIEW_BRANCHES_HAND_LANDED_EIGHT`.

The failure: the outside reviewer (`src/RimMandrake/rimflow/roles/outside_reviewer.md`) worked on macOS under a rule
that sent each of its results to a branch `origin/outside-review/<TICKET ID>`. `./publish` does run on macOS, with
`PUBLISH_INLINE=1`. Since 2026-12-02, a result comes on a branch only when `./publish` on macOS refuses it.
The refusal is for a red check that is red only on that machine.
From 6:57 to 7:35 PM PST 2026-11-30 the Conductor landed 8 such branches by hand (commits a995d5a950, be108102db, 8edc042349), and
about 86 reader tickets were still open. A branch that holds only review records costs nothing to land and needs no
read: the reader's verdict is already in its records. A branch that changes code or a test needs a reader before it
lands. The reader runs the changed test on Archmagi, on the real code and on a planted fault.

Offline simulation: no. The code is no state machine: each beat reads origin and computes the same answer again. The
tests run the real program on real git, a local bare origin with real branches.

## What one beat does

1. Fetch `origin/main` and every `origin/outside-review/*` branch.
2. Class each branch by the paths that it changes against its merge base with `origin/main`:
   - **records-only**: each changed path is one of `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl`,
     `infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl`, `infrastructure/agents/outside_reviewer_log.md`,
     a path that ends in `/polish.md`, or a def audit report `infrastructure/agents/outside_review/def_audit/<Mod>.md`
     that reads zero findings (**a-zero-finding-def-audit-lands**);
   - **waits**: any other path changes (a file under `src/`, a test, a page). A waiting branch never lands by this program.
3. Join each records-only branch, oldest commit first, into main's files: the new record and flag lines of the branch
   (its lines that its base lacks) go after main's lines, each line once; its `polish.md` changes and its def audit
   reports merge three-way (`git merge-file`).
4. The log: take the newest branch's log (newest commit of all the branches) when every line of main's log stays in
   it, in order. Else append each entry (a `## ` heading and its lines) of each landing branch that main's log
   lacks.
5. Land the changed paths with one `./publish`, and file one Workshop ticket for each waiting tip, for a reader
   (below). The Workshop Pipeline works the ticket; no hand starts the read.

## ACCEPTS (the only inputs this is built for)

- **a-clone-of-the-repo.** A git checkout with the remote `origin`, which has a `main` branch. The unit runs it in
  the dispatch clone, `/home/mandrake/rm/dispatch`.
- **reviewer-branches.** Branches under `outside-review/` that each start from some commit of main, as the role
  makes them: records appended one JSON object to a line, the log appended to.

## DOES NOT SURVIVE (not promised)

- **a-branch-rewritten-after-it-landed.** A branch whose tip moves after it landed is read again as a new branch: its
  new record lines land, and a line that it removed is a waiting reason (below), not a removal from main.
- **two-landers-at-once.** Two beats on two clones at one time can both publish the same lines; publish's replay then
  stops one of them on a conflict, and the next beat finds the lines on main. The unit runs on one machine only.

## LIMITS

- Each git call: the hang guard `GIT_TIMEOUT_S` (a local call, or a fetch over the network).
- The publish: the hang guard `PUBLISH_TIMEOUT_S`, of the class `publish` (a publish retries a push).

## PROMISES (each one is owed a test of the same name)

- **records-only-branch-lands.** A records-only branch lands: main's record and flag lines stay, in order, and the
  branch's new lines follow them, each once; one publish lands the paths. A branch that changes a file under `src/`
  does not land: its records, its flag and its change stay off main, and the reading names it with its paths.
- **a-landed-branch-is-skipped.** A records-only branch whose join changes no file is `landed` and is skipped. A
  waiting branch whose new record lines are all on main is `landed` too (a reader landed it or refused its change
  by hand); its flag line does not decide, because the flag goes with the change that a reader may refuse. A waiting
  branch with no record line is decided by its flag lines only when its tip was made before door order 19
  (2026-12-03T06:05Z). From then the outside reviewer lands its own flag lines before its change, so a later tip reads
  `landed` only when its change is on main too: each line that it adds to a file is a line of main's file. A second
  beat on the same origin publishes nothing.
- **a-reader-receipt-disposes-of-one-tip.** After a manual landing or refusal, a reader can commit
  `infrastructure/state/outside_review_receipts/<full tip>.txt` on main. Its single line is
  `landed outside-review/<name>` or `refused outside-review/<name>`. `outside_review_lander.py plan` reports that
  disposition for that exact name and tip, before any rule that would land the branch. A refused tip stays off main.
  A later tip or a receipt naming another branch still needs its own reader.
- **a-zero-finding-def-audit-lands.** A def audit report directly under
  `infrastructure/agents/outside_review/def_audit/` lands as a record when its text has the role's last line
  `read: <n> XML files; findings: 0; ...` or the header line `- Result: AUDIT 0`, and no `findings: <n>` or
  `AUDIT <n>` above zero. These wait for a reader, who files each finding as a ticket: a report with a finding, a
  file that reads neither zero line (a summary), a deleted report, and a report beside a change under `src/`. A report that does
  not merge with main's version of the file waits, named. The failure: three Work Bundles (2026-12-05, 2026-12-06,
  2026-12-08) read and landed 22 zero-finding audits by hand; 57 of the 58 reports on main read zero, the one with
  findings (UtinniPatches) gave two tickets, and 78 more zero-finding branches waited on 2026-12-08. Item
  RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_B35688871261.
- **the-log-never-loses-a-line.** No beat removes a line of main's log. The newest branch's log is taken only when
  main's log lines are a subsequence of it; else each entry that a landing branch appended and main's log lacks is
  appended, once. A branch that rewrote its log gives no entry, and the reading names it. A log that differs only in
  its last newline counts as the same lines.
- **polish-merges-or-waits.** A `polish.md` change merges three-way with main's `polish.md`. A conflict makes the
  branch wait, and the reading names the file.
- **a-bad-record-waits.** A records-only branch whose new record or flag line is not a JSON object, or that removes a
  line of its base's records, waits, and the reading names why. No line of it lands.
- **a-waiting-branch-is-named-once.** Each waiting tip gets one reader ticket, once for its tip: a later beat on the
  same tip files nothing; a new tip gets its own ticket. The ticket is `RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_<the
  first 12 hex of the tip>`, for BENCH, filed by this program (`RM_FILING_PROGRAM`). Its title names the branch, the
  full tip, the changed paths and the reader's act: run the changed test on Archmagi on the real code and on a planted
  fault, then land the change with `./publish` or refuse it, and commit the receipt of
  **a-reader-receipt-disposes-of-one-tip**. Its outcome check is `cmd:python3
  src/RimMandrake/rimflow/outside_review_lander.py settled <branch> <full tip>`, so the list_effect tick closes it.
  A tip that waits with no ticket gets one at the next beat, a tip named to the Conductor before this promise
  included. A filing that fails writes one NEEDS CONDUCTOR line with the filing's words, once for the tip, and the
  next beat files again. The failure: 50 NEEDS CONDUCTOR lines on 36 branches from 2026-11-27 to 2026-12-04 asked a
  hand to start each read, and two tips named 2026-12-03 (`outside-review/dirty-scan-hour-17`,
  `outside-review/RIMMANDRAKE_FIX_COULD_NOT_LOOK_LINT_THREE_NEW_SITES_RED_ON_MAIN`) still waited a day later with no
  reader (item RIMMANDRAKE_BUILD_CONDUCTOR_REBUILD_STEPS_FOUR_A_SIX_AND_SEVEN, step 6).
- **settled-reads-the-plan.** `outside_review_lander.py settled <branch> <full tip>` exits 1 while the plan reads
  that exact tip as `waits`, and exits 0 when it does not: the tip is landed or refused, or the branch is gone or
  points at another tip (that tip has its own ticket). `settled` exits 2, naming the cause, when the plan could not be
  read. `settled` writes nothing but the fetched refs.
- **pause-and-off-stop-it.** The pipeline pause, or `./pipe off family:outside_review_land`, stops the beat before
  any write or publish, and the reading says which. A pause store that cannot be read is a pause.
- **could-not-look-is-not-zero.** A failed fetch or an unreadable branch makes the reading `could_not_look` with its
  cause, exit 2, and nothing is written. An origin with no reviewer branch is `no_branches`, exit 0. A publish that
  fails is `not_landed` with publish's words, exit 4.
- **a-landing-that-publish-missed-counts.** When `./publish` prints no `PUBLISHED` line, the beat fetches origin.
  When `origin/main` holds each path that it wrote with the text that it wrote, the beat reads `landed` with origin's
  commit and keeps publish's words. Else it reads `not_landed`. The instance: Archmagi, 8:45 PM PST 2026-11-30, the
  dispatch clone's own sync pushed the lander's commit 59d7b2a43d, and publish then said "nothing to publish".
- **a-behind-clone-levels-first.** When the clone's `HEAD` holds a path that the beat writes in another version than
  `origin/main`, the beat runs a plain `git pull --rebase` first. When the pull refuses, nothing is written, and
  the reading names the path and the refusal.
- **a-lost-race-is-run-again.** The beat runs in the dispatch clone, which other writers share. A fetch that fails
  because another writer holds the ref ("incorrect old value provided", "cannot lock ref") runs once more. A publish
  that refuses with its own words "nothing was lost; re-run" runs once more. A second loss keeps its reading:
  `could_not_look` for the fetch, `not_landed` for the publish. The instances: Archmagi, 2026-11-30, 9:11 PM PST (the
  fetch) and 10:12 PM PST (the publish); each failed the unit and raised a timer incident.
  Any other fetch or publish error runs once and fails the beat at once, naming its cause. Test of the same name:
  `t_a_lost_race_is_run_again`; it replays on the parent of the fix with `--subject <rev>` (the class guard).
- **file-reads-take-one-git-call-per-branch.** A beat reads the files of one branch (its base and tip texts, and for a
  branch that changes code the texts at tip, main and base) with one `git cat-file --batch` call, main's texts with one
  more, and the receipts on main with one more; the plan is the same as reading each file alone. The measurement (waste
  read 57, 2026-12-16, 310 branches): 2,480 git calls before, 895 after, the same plan. Test of the same name:
  `t_file_reads_take_one_git_call_per_branch`.
Later lists beside this page: `polish.md`; `next_version.md` (none yet).
