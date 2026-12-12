# BOUNDARY: saved public readers on an empty game

Code: `src/RimMandrake/Utils/scene_empty_range.py` and `src/RimMandrake/Utils/scene_empty_game.py` and `src/RimMandrake/Utils/selftest_scene_empty_range.py` and `_asks_on_empty_game` in `src/RimMandrake/rimflow/judge_certificate.py` and `src/RimMandrake/LeaningScrub/saved_range.py`.
Test: `python3 src/RimMandrake/Utils/selftest_scene_empty_range.py`.

Declared before implementation. The adapter reads the actual version table and
range.json and invokes the public saved_range.py/read(session, staged) entry,
with only its declared scene name and a bare-success empty transport. It never
stages a real fixture, supplies native identities or replaces hooks/gates. The
existing empty-game sandbox is installed before importing the reader. No real
file write, native bridge connection, game, subprocess or model is allowed.

Range: all declared families/check IDs; missing, duplicate, foreign-module and
malformed mappings; unexpected public arity; native absence; returned nested
bar/family PASS; incomplete/ERROR/CNL replies; import/call failures; caught and
uncaught forbidden write, process and connection attempts. Existing suite and
FlowWorks adapters retain their behavior. Audit sandbox limits remain the
existing ones: ctypes/native extensions or previously open descriptors are not
made safe by this adapter. The certificate still bounds its child process.

Attempted readers and completed absence observations are separate. Hook/gate
or other exceptions remain ERROR, including the actual LeaningScrub reader's
missing-original-fixture refusal. No such error is labeled a completed check,
a native fact, or live acceptance. A returned PASS is always a vacuity refusal,
even when nested or accompanied by an error. No stage/read callback is mocked.

## PROMISES

- **actual_public_reader**: actual declared two-argument public readers execute; a mutant public reader returning nested PASS is caught and exact returned paths are named.
- **strict_mapping_and_absence**: unknown modules, arity, checks, scenes, malformed results, ERROR and CNL never count as completed absence readings; errors retain actual invocation status.
- **sandbox_stays_closed**: imports and reader bodies cannot write, launch a subprocess/model or connect through the existing sandbox, including caught forbidden acts; no original game data is fabricated.
- **certificate_conserves_errors**: the standalone certificate-call helper refuses returned PASS for each actual bar/check user and carries ERROR, missing mapping, sandbox refusal, malformed result and timeout into incomplete evidence.


The common reader now checks its actual saved primary/auxiliary fixture before
resolving the published HEAD, creating evidence directories or preparing a
judge. This is an ordering repair: a legitimate saved fixture follows the same
published identity/gate checks afterward, and an empty/changed fixture fails
cheaply with its existing ValueError. No metadata or hook is replaced.

Certificate wiring groups the actual range_scene test IDs and preserves every
bar/check user. The helper compares the child result's table identity, requested
scope, invocation/completion/error records and process exit. Timeout, malformed
output and mismatched scope remain incomplete evidence. Returned PASS refuses
all actual users even alongside a returned ERROR. The two earlier adapters'
contracts and sandbox remain intact.
