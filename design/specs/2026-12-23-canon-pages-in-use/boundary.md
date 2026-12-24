# BOUNDARY: the canon pages reach the workers and stay true (canon_use.py), Design Version 0.1.0

The canon pages (`design/canon_pages/`) say what is true in the game, one page for each subject. This code gives a job
the pages of its subject, finds a page whose source has changed, and counts two things. It writes no page.

Code: `src/RimMandrake/Utils/canon_use.py`, `src/RimMandrake/Utils/canon_page.py` (`check`, `pin`), and the calls in
`src/RimMandrake/rimflow/detached_helper.py`, `src/RimMandrake/rimflow/whole_jobs.py`,
`src/RimMandrake/rimflow/gemini_worker.py`, `src/RimMandrake/rimflow/job_result.py`,
`src/RimMandrake/Utils/canon_sweep.py` and `src/RimMandrake/Utils/publish.py`.
Tests: `src/RimMandrake/Utils/selftest_canon_use.py`, `src/RimMandrake/Utils/selftest_canon_page.py`.
In `~/hansolo`: `harness/canon_note.py`, called by `harness/solo_loop.sh` and `harness/window_loop.sh`, with
`harness/selftest_canon_note.py`.

    python3 src/RimMandrake/Utils/canon_use.py pages "<title>" [--brief FILE]   the pages a job of that name gets
    python3 src/RimMandrake/Utils/canon_use.py count                           both counts
    python3 src/RimMandrake/Utils/canon_use.py daily [--force]                 the daily check (canon_sweep.py runs it)

## ACCEPTS

- **a-pinned-page.** A page counts when `design/canon_pages/<name>.md` and its `<name>.lock.json` stand in the clone. The
  order is the order of `design/canon_pages/INDEX.md`, then the name.
- **a-job-with-a-name.** The subject comes from the job's name (ticket, title, mod). Only when the name holds no subject,
  the brief is read: a subject in its first line, or one named twice or more. More names of a subject, and the pages of
  a mod whose name is not its subject, stand in `src/RimMandrake/Utils/canon_subjects.json`.

## DOES NOT SURVIVE (not promised)

- **a-subject-under-another-name.** A job that names its subject in words that no page name and no row of
  `canon_subjects.json` holds gets no page. A row there repairs it.
- **a-run-that-writes-no-line.** A worker that writes no `CANON PAGE:` line is counted as "gave no answer". Nothing
  asks it again.
- **a-new-ruling-that-no-page-cites.** The check compares cited text. It cannot see a ruling that no page cites.

## PROMISES (each one is owed a test of the same name)

- **a-jawa-job-names-the-jawa-page.** The brief of a detached run, of a direct line and of a whole job for Gemini or
  Codex names `design/canon_pages/jawa_clan.md` when the job is about the Jawa clan, before it names old design files.
- **a-job-with-no-page-gets-no-word.** A job whose subject has no page, and a job of the pipeline, gets no line about pages.
- **a-biome-is-found-by-its-mod.** The mod folder, the spaced name and the capital form of a biome give its page, then the
  page of all biomes when that page stands. A mod with another name than its biome is found by its row.
- **the-job-s-name-decides-before-the-brief.** When the name holds a subject, a subject that the brief only mentions adds
  no page. Common words ("the game", "the world") are no subject.
- **a-fresh-start-role-gets-no-page.** A blind judge, a fresh reader and the like get no page.
- **a-red-page-says-so-in-the-brief.** A page with a changed source is still named, with the changed line beside it.
- **a-launch-never-fails-on-the-pages.** When the pages cannot be read, the brief goes out and says so in one line.
- **one-log-line-for-a-changed-source.** A changed line in a cited source gives one Conductor log line that names the page
  and the source line. A second run on the same day writes none, and a green check writes none.
- **a-page-that-cannot-be-read-is-told.** A daily check that could not look writes one line that says so, never green.
- **a-source-in-another-repo-is-read-at-its-origin-main.** The daily check, the brief and `canon_page.py` (`check`, `pin`,
  `show`) read a cited file of another repo (`~/hansolo`) at that repo's origin/main, so an old checkout makes no page red. A file not landed there yet is read
  from the disk. A machine without that repo could not look.
- **a-landing-that-changes-a-cited-line-warns.** `./publish` prints the red page after a landing that changed a file the
  page cites, prints nothing for another landing, and never changes its exit code.
- **the-worker-s-answer-is-kept.** At the end of a run that was given a page, each `CANON PAGE:` line of its result is
  kept: the fact that was not there, or that nothing was missing, or that the run gave no answer.
- **the-form-check-asks-for-the-line.** `job_result.py check`, run by a worker whose brief names pages, asks for the
  `CANON PAGE:` line of each page that has none. A worker with no page is asked for nothing.
- **a-repair-is-counted-when-a-red-page-is-pinned.** Pinning a page whose old lock was red adds one repair to its lock. A
  new page, a reworded page and a source line that only moved add none.
- **one-command-prints-both-counts.** `canon_use.py count` prints the facts not found and the page repairs. A count that
  has no reading says "not measured", and a machine that did not answer is named.
