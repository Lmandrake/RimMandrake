# BOUNDARY: the Truestore reaches the workers and stays true (truestore.py), Design Version 0.2.0

The Truestore (`design/truestore/`) is the kept, correct reference pages of the game, one page for each subject. This
code gives a job the pages of its subject, and finds a page whose source has changed. It also finds the old name of the
Truestore in every tracked file that is no record of the past, and counts two things. The code writes no page.

Code: `src/RimMandrake/Utils/truestore.py`, `src/RimMandrake/Utils/truestore_page.py` (`check`, `pin`, `retire`), and the calls in
`src/RimMandrake/rimflow/detached_helper.py`, `src/RimMandrake/rimflow/whole_jobs.py`,
`src/RimMandrake/rimflow/gemini_worker.py`, `src/RimMandrake/rimflow/job_result.py`,
`src/RimMandrake/Utils/truestore_sweep.py` and `src/RimMandrake/Utils/publish.py`.
Tests: `src/RimMandrake/Utils/selftest_truestore.py`, `src/RimMandrake/Utils/selftest_truestore_page.py`.
In `~/hansolo`: `harness/truestore_note.py`, called by `harness/solo_loop.sh` and `harness/window_loop.sh`, with
`harness/selftest_truestore_note.py`.

    python3 src/RimMandrake/Utils/truestore.py pages "<title>" [--brief FILE]   the pages a job of that name gets
    python3 src/RimMandrake/Utils/truestore.py count                           both counts
    python3 src/RimMandrake/Utils/truestore.py names                           the living files that say the old name
    python3 src/RimMandrake/Utils/truestore.py daily [--force]                 the daily check (truestore_sweep.py runs it)

## ACCEPTS

- **a-pinned-page.** A page counts when `design/truestore/<name>.md` and its `<name>.lock.json` stand in the clone. The
  order is the order of `design/truestore/INDEX.md`, then the name.
- **a-job-with-a-name.** The subject comes from the job's name (ticket, title, mod). Only when the name holds no subject,
  the brief is read: a subject in its first line, or one named twice or more. More names of a subject, and the pages of
  a mod whose name is not its subject, stand in `src/RimMandrake/Utils/truestore_subjects.json`.
- **the-old-name-until-its-day.** Until 2027-01-07 the code also reads what was written before 2026-12-24: a brief,
  a result line (`CANON` in place of `TRUESTORE`), the kept answers of a machine, and the folder of a HanSolo run. `src/RimMandrake/Utils/truestore_old_names.json`
  holds each old file with its last day.

## DOES NOT SURVIVE (not promised)

- **a-subject-under-another-name.** A job that names its subject in words that no page name and no row of
  `truestore_subjects.json` holds gets no page. A row there repairs it.
- **a-run-that-writes-no-line.** A worker that writes no `TRUESTORE PAGE:` line is counted as "gave no answer". Nothing
  asks it again.
- **an-old-name-split-over-two-lines.** The check of the old name reads one line at a time.
- **a-new-ruling-that-no-page-cites.** The check compares cited text. It cannot see a ruling that no page cites.

## PROMISES (each one is owed a test of the same name)

- **a-jawa-job-names-the-jawa-page.** The brief of a detached run, of a direct line and of a whole job for Gemini or
  Codex names `design/truestore/jawa_clan.md` when the job is about the Jawa clan, before it names old design files.
- **a-job-with-no-page-gets-no-word.** A job whose subject has no page, and a job of the pipeline, gets no line about pages.
- **a-biome-is-found-by-its-mod.** The mod folder, the spaced name and the capital form of a biome give its page, then the
  page of all biomes when that page stands. A mod with another name than its biome is found by its row.
- **the-job-s-name-decides-before-the-brief.** When the name holds a subject, a subject that the brief only mentions adds
  no page. Common words ("the game", "the world") are no subject.
- **a-fresh-start-role-gets-no-page.** A blind judge, a fresh reader and the like get no page.
- **a-red-page-says-so-in-the-brief.** A page with a changed source is still named, with the changed line beside it.
- **a-launch-never-fails-on-the-pages.** When the pages cannot be read, the brief goes out and says so in one line.
- **a-long-unbroken-text-costs-no-minutes.** The scan for a job's subject reads a long run of characters with no space in
  one pass. Red on the base: 150 KB of it held a launch for more than 100 s.
- **one-log-line-for-a-changed-source.** A changed line in a cited source gives one Conductor log line that names the page
  and the source line. A second run on the same day writes none, and a green check writes none.
- **a-page-that-cannot-be-read-is-told.** A daily check that could not look writes one line that says so, never green.
- **a-source-in-another-repo-is-read-at-its-origin-main.** The daily check, the brief and `truestore_page.py` (`check`, `pin`,
  `show`) read a cited file of another repo (`~/hansolo`) at that repo's origin/main, so an old checkout makes no page red. A file not landed there yet is read
  from the disk. A machine without that repo could not look.
- **a-key-may-name-a-retired-file.** A key `old-designs:<path>` is read at the git tag `old-designs` of the repo that held
  the file, so a design page can leave the live tree and the Truestore page that rests on it stays green. A file that is
  not at the tag is red. `truestore_page.py retire <file>...` changes the keys and the locks, and refuses when a cited text is
  not at the tag. `./old-designs` reads the tag. A cited line in which the path of such a file now reads `old-designs:<path>`
  is no changed line.
- **a-cited-ticket-is-read-where-it-stands-now.** A key that names a ticket under `infrastructure/state/items/` is read in
  `items/` or in `items/closed/`, whichever holds the ticket now. The close or the reopen of a cited ticket makes no page
  red and warns of nothing. A changed text, or a ticket in neither folder, is red.
- **a-landing-that-changes-a-cited-line-warns.** `./publish` prints the red page after a landing that changed a file the
  page cites, prints nothing for another landing, and never changes its exit code.
- **a-ruled-line-whose-source-holds-no-words-of-his-is-red.** On a page that carries the sentence "Each RULED line on this
  page cites his own words.", a statement with no mark (PROPOSED, DELEGATED, BUILT, OPEN) is red when no cited line holds
  quoted words of his. `the_ship.md` carries it. The danger: an agent's story that later agents read as his ruling.
- **the-worker-s-answer-is-kept.** At the end of a run that was given a page, each `TRUESTORE PAGE:` line of its result is
  kept: the fact that was not there, or that nothing was missing, or that the run gave no answer.
- **the-form-check-asks-for-the-line.** `job_result.py check`, run by a worker whose brief names pages, asks for the
  `TRUESTORE PAGE:` line of each page that has none. A worker with no page is asked for nothing.
- **a-repair-is-counted-when-a-red-page-is-pinned.** Pinning a page whose old lock was red adds one repair to its lock. A
  new page, a reworded page and a source line that only moved add none.
- **one-command-prints-both-counts.** `truestore.py count` prints the facts not found and the page repairs. A count that
  has no reading says "not measured", and a machine that did not answer is named.
- **a-run-from-before-the-rename-is-still-heard.** A run whose brief, result line or folder carries the old name keeps its
  answer, and the answer names the page in the folder where it stands now.
- **an-old-name-is-told.** `truestore.py names` ends with 1 when a tracked file here or in `~/hansolo` says the old name.
  The command also names each page in the old folder and each old file past its last day. The daily check writes them in
  one Conductor log line. A landing that says the old name prints a warning. The check leaves alone the word `canon`, a
  "Wookieepedia canon page" and every path under `not_living` in `truestore_old_names.json`. The check refuses nothing.
