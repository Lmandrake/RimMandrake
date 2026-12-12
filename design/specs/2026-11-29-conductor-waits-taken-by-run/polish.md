# Polish beside the page `boundary.md` (a dated wait that names the Conductor is taken by a run)

Lines here are not tickets. The next Work Bundle that changes the named file takes the line, does it, and removes it.
- `src/RimMandrake/rimflow/owed.py`: `_lane_attempts()` (line 494) reads only `attempts` and skips `cleared[*].attempts`, unlike `list_dispatch.conductor_take()` (line 1197). risk: on a reopened alarm item whose take run was moved under `cleared` by an auto-clear, `list_dispatch` treats the take offer as spent while `take_check.py` still reports it `UNTAKEN` (exit 1).
- `design/specs/2026-11-29-conductor-waits-taken-by-run/boundary.md`: lines 28 and 67 still say "five acts" while `list_dispatch.py` `TAKE` (line 5065) and `selftest_list_dispatch.py` (line 433) now say "six acts".
