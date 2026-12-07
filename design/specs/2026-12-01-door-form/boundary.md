# Publish door form

Code: `src/RimMandrake/Utils/publish.py` and `src/RimMandrake/Utils/run_selftests.py`.

## ACCEPTS

- A normal explicit-path publish and its committed replay candidate, the whole-tree and pipeline check lists, and the checks' exit statuses and diagnostics.
- The existing nightly entry point and its refreshed main checkout.
- Concurrent writers whose changes can be reconciled by Git or a deterministic repair for the path.

## DOES NOT SURVIVE

- Incompatible overlapping edits to substantive content. The door keeps the local commit and upstream bytes and names the affected paths.
- An unavailable or rejecting remote, or an abandoned Git index lock. The existing apparatus error handling names the failed operation.

## PROMISES

- **Form advises.** a pre-existing form red already on origin reports one line and leaves the landing and its behaviour checks running. A repairable generated view can be rebuilt and rechecked in the same landing. A new form red that the commit itself caused (or whose automatic repair cannot clear it) is handed back to its maker with the commit kept on HEAD.
- **Behaviour refuses.** a new wrong result still refuses and restores the publisher's changes for repair. A mixed failure retains its behaviour verdict.
- **Nightly checks all.** the nightly runs the full configured door set on one main commit, including retired-name and other form checks. One red report names the tested commit and every red check.
- **Retry preserves writers.** the door retries a moved origin in the same call. A reconciled change contains both writers' contributions. An incompatible edit leaves both revisions recoverable.

- **The ledger view repair reads only stale or missing views.** The repair lists mods with missing or stale views. An edited view reports and leaves the fact to its writer.

## LIFE CYCLES

Publish checks the candidate before pushing. A generated repair joins the candidate and gets checked again. A push race refreshes the base. The nightly checkout stays separate from the writer's clone. It files the alarm after testing. The existing nightly
timer hold stays in force while no mod has a passed version.

## LIMITS

The existing Git, check and lock bounds remain for apparatus failures. A generated repair is tried once per landing. A repeated repair can loop when a generator cannot produce the required bytes. The stale-view cases in the seven-day census show the need for a repair and recheck.

## OFFLINE SIMULATION

Yes. Local bare remotes and fixture checks decide the landing, concurrent change and nightly alarm promises. No game, live service or main push is needed for these tests.
