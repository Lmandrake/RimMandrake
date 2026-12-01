# Outside Reviewer Log

## PREFLIGHT   Mon Nov 30 18:50:08 PST 2026
- files: src/RimMandrake/Utils/selftest_check_tree_owner.py (check only, not read)
- result: SKIPPED
- what: Preflight check of loop commands on Desktop macOS. `./sync --dry-run` (RC=0, IN SYNC 04f9f066d), open ticket list (RC=0, 94 open tickets), brief print for `RIMMANDRAKE_READ_FIX_064D2F1738_WITH_FRESH_EYES` (RC=0), `fresh_reader.py holds` (RC=1, DIRTY), and `code_review_status.py check` (RC=3, UNREADABLE) all ran. `./publish` cannot run on this macOS machine, so commits will land on `outside-review/<TICKET ID>` branches per `outside_reviewer.md`.
- landed: branch outside-review/PREFLIGHT
- machine: `./publish --help` exited RC=6: `publish: the publish process (pid 55478) ended with no exit code (killed, or the machine stopped it); its output is in /Users/mandrake/dev/RimMandrake/.git/publish-jobs/1796093339915929000-55458. A local commit may wait: run ./publish again`; `PUBLISH_INLINE=1 ./publish --help` exited RC=0, but `PUBLISH_INLINE=1 ./publish` on `outside_reviewer_log.md` exited RC=2 with `could not open the check slot line /home/mandrake/rm/.check-slots ([Errno 45] Operation not supported: '/home/mandrake')` and `REFUSED: 1 whole-tree check(s) red after your commit: src/RimMandrake/rimflow/selftest_entrypoint_inventory.py (subprocess.CalledProcessError: Command '['git', ..., 'add', '-A']' returned non-zero exit status 128.)`.

## RIMMANDRAKE_READ_FIX_064D2F1738_WITH_FRESH_EYES   Mon Nov 30 18:57:03 PST 2026
- files: src/RimMandrake/Utils/selftest_check_tree_owner.py
- result: CLEAN
- what: Read `selftest_check_tree_owner.py` against its actual boundary page `design/specs/2026-11-27-check-tree-owner/boundary.md` (the brief listed an unrelated unreadable page `testq/boundary.md`). All seven promises have matching named tests that verify the real behavior (SIGTERM/SIGHUP cleanup, SIGKILL next-run reap, imported `wrong_check` exit and SIGKILL reap, live owner kept across publish and 3-day sweep, aged unmarked check trees swept while young and in-use trees stay). No broken promise, test gap, or wrong test line found.
- landed: branch outside-review/RIMMANDRAKE_READ_FIX_064D2F1738_WITH_FRESH_EYES
- machine: `selftest_check_tree_owner.py` could not run to completion on macOS because `publish._kill_own_sessions()` and `selftest_own_dirs.proc_start()` depend on Linux `/proc`; `./publish` cannot run on macOS (same refusal as PREFLIGHT).
