# BOUNDARY: review sheets are served off helpers' clones, Design Version 0.1.0

Code: `src/RimMandrake/Utils/art/serve_gated.py`, `pool_clone_gate` and `helper_clone_roots` (the first gate that
`main()` runs on a sheet, on the art route and the non-art route). Item:
`RIMMANDRAKE_SERVE_HELPER_SHEETS_OFF_POOL_CLONES_TWO_PINNED_TODAY`. Written 2026-11-28. Each promise has a test of its
name in `src/RimMandrake/Utils/art/selftest_serve_pool_clone_gate.py`. The gate keeps no state, so the page has no LIFE
CYCLES. The rest of `serve_gated.py` is not on this page.

Why: a sheet server writes the owner's picks into the tracked `decisions.json` beside the sheet. When a helper served a
sheet from its own clone, that clone held unlanded work for as long as the owner might click, and `disk.pool_breach`
read it as stranded work. On 2026-11-22 two pool clones were pinned so. A sheet for the owner is served from a seat
clone, after the work that built it is published.

## ACCEPTS (the only inputs the gate is built for)

- **a-sheet-path.** The `--sheet` path as given, absolute or relative to the current directory.
- **the-helper-clone-roots.** Read at call time from `scratch_clone.py`: `pool_root()` (`RM_POOL_ROOT`, else
  `/home/mandrake/rm/runs/clones`), the retired pool path `/home/mandrake/rm/relentless/clones` (the same directory on
  disk, reached by a second path, not a symlink), and `scratch_root()` (`RM_SCRATCH_ROOT`, else
  `/home/mandrake/rm/scratch`).

## DOES NOT SURVIVE (not promised)

- **a-helper-clone-outside-the-roots.** A clone in an agent's session directory, or a pool reached by a third path
  that `scratch_clone.py` does not name, is not recognised. The gate then answers 0.
- **a-seat-clone-with-unlanded-picks.** The gate does not check that the seat clone is level with origin/main. Picks
  that the owner writes in the seat clone are that seat's to land.

## PROMISES (each one is owed a test of the same name)

- **sheet-in-a-pool-clone-is-refused.** A sheet under the pool root, or under its retired path, is refused with exit 4.
- **sheet-in-a-scratch-clone-is-refused.** A sheet under `scratch_root()` is refused with exit 4.
- **sheet-in-a-seat-clone-passes.** A sheet in `/home/mandrake/rm/bench` answers 0 and prints nothing.
- **pool-root-read-at-call-time.** The pool root is read when the gate runs (`RM_POOL_ROOT`), and a relative `--sheet`
  inside a pool clone is refused.
- **refusal-names-the-seat-clone-route.** The refusal names its path to pass: `./publish`, then in the seat clone
  (`/home/mandrake/rm/bench`) sync, rebuild the sheet and run `serve_gated.py` there.
- **both-routes-refuse-before-any-other-gate.** `main()` refuses a sheet in a pool clone for that reason on the art
  route and on the non-art route, before the stamp, non-art, pre-review and freshness gates.
- **roots-unreadable-is-could-not-look.** When the roots cannot be read, the gate answers 5, names the cause, and
  serves nothing.

Later lists beside this page: `polish.md` and `next_version.md` (none yet).
