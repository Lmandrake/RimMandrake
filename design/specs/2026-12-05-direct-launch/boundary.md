# The launch and the end of a direct line's run

The owner's principle of 2026-12-05: known work is done directly; the pipeline is for what must be found out
(`CLAUDE.md` §Known work is done directly). His addition at 1:45 PM: "just a record keeping system. NO constant ticket
updating, kill agent, new agent nonsense!!!". The line itself is on the [direct line](../2026-12-05-direct-line/boundary.md)
page.

Code: `src/RimMandrake/rimflow/detached_helper.py`: `launch --direct`, `open_direct`, `open_line_of`, `direct_item`, `direct_message`
(`DIRECT_FOOTER`) and `direct_owed`.
Tests: `src/RimMandrake/rimflow/selftest_direct_launch.py`.

    python3 src/RimMandrake/rimflow/detached_helper.py launch --seat BENCH --direct "<one line>" --brief-file F \
        --budget-usd USD --model M     [--item <id>: the line's id, or a filed ticket to take as a direct line]

A helper works only the direct line it was launched on; it never takes or opens another line.

## PROMISES

- **a-direct-line-is-read-from-the-clone-ledger.** The launch reads the line from the clone's own ledger: a filing of
  kind `direct` gives its one line. A work ticket, a note that names the line, or a clone that is not there reads as no
  line, and nothing raises.
- **the-direct-brief-asks-for-no-ceremony.** The direct footer asks for no claim, no PROGRESS, no LEFT OPEN and no
  remainder. It asks for one `rimflow direct close` when the job is done, says the same run goes on to the end, and asks
  for one `Direct: <what the pipeline did not find>` line. It is shorter than the ordinary footer.
- **a-lane-launch-of-a-direct-line-gets-the-short-brief.** When the Workshop list's dispatcher launches an open line by
  `--item` alone, the launch reads the clone ledger, marks the run's record direct and gives the run the direct footer.
  A ticket's launch keeps the ordinary footer.
- **the-conductor-opens-a-mine-line-and-launches-it.** From the Conductor's window, `--direct` opens the line `mine`,
  published, and launches its one worker on it; the run's record is marked direct.
- **an-id-or-a-filed-ticket-is-taken.** `--item` with a new id gives the line that id. `--item` with a filed ticket marks
  that ticket `mine` and launches it; it is not filed again.
- **a-second-launch-of-an-open-job-uses-its-line.** From the Conductor's window, `--direct` with the id or the words of
  a line that is still open opens no second line, so the guard ONE LIVE RUN PER ITEM refuses a second run while the first
  one lives, on either machine. The id of a filed ticket takes the ticket, as `--item` does. A closed line's job opens a
  new line.
- **a-worker-never-launches-it-opens-an-open-line.** From a launched run, or from another seat, `--direct` starts
  nothing and refuses nothing: it opens the line `open`, and the Workshop lane starts it once.
- **the-wording-check-prints-notes-only-on-a-direct-line.** A direct brief with a wording fault still launches; the
  fault is printed as a note. An ordinary brief with the same fault is returned as before (rc 5).
- **a-failed-open-starts-nothing.** When the line could not be opened, no run starts (rc 1). An empty line asks for the
  line or an item (rc 2).
- **a-refused-launch-writes-no-mark.** From the Conductor's window the line opens `mine` (or a filed ticket is marked
  `mine`) only after every refusal of the launch has passed: the holds, the offs, the router, the machine's load line
  and the spend cap. A refused launch writes no ledger event. `selftest_direct_launch.py::t_a_refused_launch_writes_no_mark`.
- **a-direct-run-ends-with-no-relaunch-and-wakes-the-conductor.** The end of a direct run plans no continuation and
  files no remainder, also when the run failed. When the line is still open, the end says what the run was still doing
  and the one `rimflow direct close` that is owed, and it wakes the Conductor with that line.
- **a-direct-line-closed-by-its-own-run-still-wakes.** A direct line that its own run closed still wakes the Conductor,
  with nothing owed.
