# BOUNDARY: Guardian draws pictures of the one art queue

Code: `src/RimMandrake/Utils/artpipe/awaydraw.py` (both ends of the call), `Slots` and `--away` in `artpiped.py`, the unit
`src/RimMandrake/Utils/systemd/stevedesktop/rm-art-away.service`. Tests: `src/RimMandrake/Utils/artpipe/selftest_awaydraw.py`.
The picture call itself: `design/specs/2026-11-24-art-daemon-over-the-one-door/boundary.md`. The watch on it:
`design/specs/2026-12-25-job-watcher/boundary.md`.

The split: the art daemon on Archmagi keeps the queue, the claim, the prompt, every gate, the retries, the Codex leave line
and the registry. Guardian only makes the picture call, through the Codex door on Guardian, and sends the picture back. So there is
one queue, one record and one reader of the account, and no job can be claimed twice. A daemon of its own on Guardian was not
built: it would need the queue folder over the network, where two machines append to one registry, and the reference
pictures of the jobs are paths on Archmagi's disks.

The way: `ssh -W` from Archmagi to a port on Guardian's loopback address. One connection is one drawing, or one request for several
pictures (`draw_many`, `design/specs/2026-12-25-art-drawn-together/boundary.md`).

Offline simulation: yes. The tests run the real daemon and the real service on one machine, with a fake worker and a fake `ssh`.

## ACCEPTS

- `artpiped.py --away HOST`: an ssh name of a machine that runs `awaydraw.py serve`.
- `--offers N` of the service: how many drawings at once. The number lives on Guardian, in the unit.

## PROMISES

- **a_picture_drawn_away_arrives_like_one_drawn_here.** Same place, same manifest, same registry line, same gates; each job is drawn
  once; both machines draw at the same time. The manifest and `throughput.jsonl` say where in `drawn_on` (null: Archmagi).
- **a_dropped_drawing_goes_back_to_pending.** The service dies or the line breaks: the job waits again with no attempt spent.
- **a_machine_that_does_not_answer_holds_nothing.** Archmagi draws on alone.
- **a_dead_login_away_stops_only_that_machine.** Guardian has its own sign-in file. Only its slots go, until it offers them again.
- **a_slow_machine_away_does_not_slow_this_one.** The daemon halves its count for good when Codex gets slow. It judges that by the
  pictures drawn on Archmagi only: a stall of Guardian's disk is not a slow Codex.
- **a_changed_offer_is_taken_without_a_restart.** The daemon asks at every `PREFLIGHT_RECHECK_S` (300 s).
- **no_signin_offers_nothing.**
- **a_lost_caller_ends_its_drawing.** No allowance is spent on a picture that nobody waits for, and no folder stays.
- **a_stop_finishes_the_running_drawing.** A restart of the service loses no picture.
- **the_thread_index_is_there_before_a_drawing.** Codex reads its thread index at each start and rebuilds a missing one from
  every old session, which takes longer than a picture's deadline. The service copies the finished one first.
- **a_claim_does_not_read_the_whole_queue_again.** The order of the waiting jobs is kept for `QUEUE_READ_FRESH_S`, so many slots
  stay full. A job that arrives counts at once, and the job to take is read again first.
- **the_unit_draws_on_the_work_disk_and_comes_back.** Its files and Codex's
  thread index are on `~/rmbig` (from the slow disk each start read the index for minutes); systemd starts it again. The unit mounts
  folders of `~/rmbig/artaway/codex` over the ones of `~/.codex` that Codex writes for each picture, so the sign-in file stays the one.
- **old_codex_files_do_not_fill_the_work_disk.** Files older than `KEEP_S` go from the folder that `--codex-files` names, and from no other.
- **the_index_keeps_no_row_of_a_deleted_session.** Each hour a side process takes the sessions older than `KEEP_S` out of the service's own
  thread index (`$CODEX_SQLITE_HOME`), one session at a time. The index of the sign-in folder stays whole. Evidence: on 2026-12-27 the
  index held 4,050 sessions, 327 of them with a file, and had grown to 4.4 GB in two days; one Codex start read 377 MB, and 21 MB
  without the old rows.

## LIMITS

- `MAX_OFFER` 32: danger: an offer above the daemon's thread pool would claim jobs that no thread draws.
- `QUEUE_READ_FRESH_S` 300 s: danger: a changed priority of a waiting job is never seen. With 1,240 waiting jobs one reading of
  the queue took 5 to 20 s.
- `KEEP_S` 6 h: danger: the pictures that Codex keeps fill the fast disk, where every test of Guardian runs.
- `READY_S` 60 s: danger: a hung ssh stops the claims, which wait for this answer; a measured one takes 0.3 s.
- A drawing has the door's own deadline. The outer end is that deadline, the slot wait and `READY_S`.
- `ServerAlive` 15 s x 8: danger: a dead Guardian holds its jobs in `active/`; after 2 minutes they go back.

## DOES NOT SURVIVE

- A picture that is finished when the line breaks is drawn again: the job had no record of it.
- Codex's own session files and pictures of a drawing on Guardian, after `KEEP_S`. The picture itself is on Archmagi.
