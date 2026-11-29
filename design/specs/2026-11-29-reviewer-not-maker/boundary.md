# Boundary: a run never marks its own bytes clean, Design Version 0.1.0

Item CODE_REVIEW_ENFORCE_REVIEWER_NOT_AUTHOR, 2026-11-29. The fault: the r9 hose fixer marked its own 10 files READ-CLEAN
(`2bb9d38c30`, the same timestamp as its fix `ab9a5392c9`), and the next reviewer skipped them as already clean. The harm
is live: `fresh_reader.py file` leaves out each file that already has a review record, so a fixer that marks its own fix
clean files no fresh reader at all. Before this page, no commit said which run made it, so `mark-clean` could not tell
the maker from a reader.

Code: `src/RimMandrake/Utils/review_identity.py` (`maker_marks`, `parse_makers`, `maker_of`, `maker_refusal`),
`src/RimMandrake/Utils/publish.py` (`with_maker_trailers`), `src/RimMandrake/Utils/code_review_status.py`
(`cmd_mark_clean`).

Offline simulation: yes. The tests drive the real `code_review_status.py mark-clean` CLI against a throwaway git repo
whose commits carry the message that publish's own `with_maker_trailers` builds.

## ACCEPTS

- **a-run-environment.** The maker's identity is read from its environment at landing time: the session id
  (`CLAUDE_SESSION_ID`, else `CLAUDE_CODE_SESSION_ID`) and the run unit (`RM_ROLE_UNIT`, else `RM_DETACHED_UNIT`).
- **a-publish-landing.** A commit made by `./publish` with named paths.

## DOES NOT SURVIVE (not promised)

- **a-commit-outside-publish.** A plain `git commit`, or a commit made before 2026-11-29, carries no maker trailer, so
  its maker is unknown and a mark on its bytes is accepted as before.
- **a-named-reviewer-who-is-the-maker.** `--reviewer-seat X --reviewer-agent Y` with no `--reviewer-session` is the
  recorder's word. The quiet scan records its subagent reader this way, from the fixing run. A maker that names a false
  reviewer is not stopped; the guard stops the honest self-mark.
- **a-maker-with-a-new-session-and-unit.** A later run of the same item (a `LEFT OPEN:` relaunch) has a new session and a
  new unit, and reads as another run.

## PROMISES (each one is owed a test of the same name)

- **publish-stamps-the-maker.** `with_maker_trailers` adds `Made-in-session: <id>` and `Made-in-unit: <unit>` to the
  commit message when the environment names them, keeps any `Door-skipped:` trailer in the same block, and adds nothing
  when the environment names neither.
- **the-maker-session-mark-is-refused.** `mark-clean` with no named reviewer, on bytes whose last commit names the
  recorder's session, exits 2, records nothing, and its refusal names the path to pass
  (`fresh_reader.py file --fix <sha> <path>`).
- **the-maker-unit-mark-is-refused.** The same, when the last commit names the recorder's unit and another session.
- **a-named-reviewer-session-of-the-maker-is-refused.** `--reviewer-seat X --reviewer-session <the maker's session>` from
  another run exits 2 and records nothing.
- **another-run-may-mark.** A recorder whose session and unit differ from the maker's marks the file clean (exit 0), and
  so does the maker's own run when it names another reviewer with no session (the quiet scan's subagent reader), or a
  `--gpt-job` whose receipt shows that the job read these bytes (the GPT job is the reviewer, not the recorder's run).
- **an-unstamped-commit-is-not-refused.** Bytes whose last commit carries no maker trailer are marked as before (exit 0).
- **a-later-commit-by-another-run-names-the-maker.** The maker is read from the last commit that changed the file, so
  when another run changed the file after the maker, the first maker may mark those bytes.
- **could-not-look-refuses.** When git cannot say which commit wrote the bytes, `mark-clean` exits 2 with the cause and
  records nothing; it never records a mark whose maker is unknown for that reason.
