art.py install: the pre-push art guard (art_guard.py) refuses as UNLEDGERED any install whose reason is not one it accepts, so pick the reason by the kind of install. A judge-kept picture: --why must start 'delegated: art <repo path of the verdict file>' with the path as the FIRST word after the prefix (art_guard.delegated_verdict reads tok[0] and checks the file exists in the clone). Any other --why records reason agent-why, and the pre-push hook refuses the push as UNLEDGERED. Run art_guard.py range origin/main..HEAD before ./publish: 'worktree' reads 0 even when the push will be refused.

- Filed 2026-11-27 (RIMMANDRAKE_AUTOBUILD_PYRELANDS_SEVEN_BARS_LEFT): art.py install with --per-ruling records reason 'conductor-ruling', and the pre-push art guard refuses it; a keep by a delegated art judge is installed with --why 'delegated: art <verdict file>' and no --per-ruling (reason agent-why).
- Filed 2026-11-27 (EXTRA_LOOKS_WIRE_AS_THEY_TRICKLE_IN): art.py install of a mechanical copy (bytes that already exist, put at a new path by a script) must pass --reason script:<repo path of the writer>; a --why alone is refused at push by art_guard (UNLEDGERED: 'agent-why' is not a mechanical tag). A judged install passes with --why 'delegated: art <verdict file>'. The guard reads the newest live event per path, so reinstalling with the right reason clears it.

Repairing an unpushed install with the wrong --why: re-running art.py install answers 'already-live' and writes no event while the target file already holds the same bytes. Undo your own local commit, restore the art shard from HEAD, delete your target PNGs, then install again (2026-12-02, carbon-freezing line).
item: RIMMANDRAKE_AUTOBUILD_PYRELANDS_SEVEN_BARS_LEFT
item: EXTRA_LOOKS_WIRE_AS_THEY_TRICKLE_IN
item: JUNK_RESKIN_REDO_REDRAW_NINE_LIVES
home: skills/rimworld-review-sheets
home: skills/rimworld-art-evaluation/references/traps.md
home: skills/generating-rimworld-sprites

Fixed 2026-12-05 (RIMMANDRAKE_REMAKE_ODDU_OPEN_CLOSED_NO_FACINGS_HYDROCARBON_INEDIBLE): art.py install now refuses a --why alone whose first word after 'delegated: art ' is not a file in the clone, with the same test the push guard uses (artledger.delegated_verdict_file). Write the verdict file before the install.
