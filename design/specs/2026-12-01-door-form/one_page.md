# Door form

Item `RIMMANDRAKE_MAKE_DOOR_FORM_LINTS_REPAIR_OR_PRINT_NEVER_REFUSE`. The [slender plan](../2026-12-01-slender-pipeline/plan.md#the-rails) governs this work.

The door keeps the current change selection. A form finding prints one line, or repairs a generated view and checks that repair. A check that finds a wrong result still refuses. The nightly reads the full door set on a clean copy of main. It sends one alarm with the checked commit when that set is red. The door retries a moved origin and reconciles two writers' changes where it can preserve the meaning of both.

## Acceptance

- Plant a form finding and a behaviour failure, alone and together, in temporary repositories. Publish a form-only change. Refuse and roll back a change with a behaviour failure. Check the final remote tree in both cases.
- Plant stale output, then exercise a repair alongside an advisory finding. Check that the regenerated file lands and that paths outside the repair keep their bytes.
- Run the full nightly set in a fixture with two reds. Check that exactly one report goes to the existing alarm route and names the tested commit and both checks. Check that a retired-name finding stays red at night.
- Move a local bare origin during a push. Retry in the same call. Reconcile concurrent safe edits without losing either writer's work. Preserve both versions and name the paths when concurrent edits give a file incompatible meanings.
- Read all 337 rows of the [refusal census](../2026-11-29-one-control-store/refusals_7d.md). Print the disposition for each recorded class. Preserve all 11 known behaviour refusals. Name which truncated records cannot be decided from the census.

## Rule text owed

For `CLAUDE.md`, replace the publish-door refusal sentences under “The pipelines before the Maturation Pipeline are retired” with:

> The retired-name checks report at `./publish` and run in the nightly door sweep. The host check still refuses a retired unit or folder.

Under “After a change, only the checks that the change touches run again”:

> At `./publish`, a wrong result still refuses. A fault of form repairs itself when the door can do so safely. Otherwise the door prints one line and continues. The nightly runs the full door set on main. A red door sweep sends one alarm with the checked commit.

Replace the publish refusal line under the polish rule with:

> In a helper run, `./publish` prints a new polish line that names a changed file and lacks a `risk:` or `record:` part. Fix the polish in the same run.

## Seven-day refusal replay

Run `python3 design/specs/2026-12-01-door-form/replay.py`. It reads all 337 rows and applies the current form classification to the recorded refusal classes. Some rows record a test name without its failure and others have no test name. The census does not retain every candidate commit.

| Census class | Rows | Replay |
|---|---:|---|
| Behaviour test | 11 | 11 refuse |
| Form lint | 120 | 112 continue, 4 refuse, 4 unresolved |
| Stale generated file | 23 | 23 repair or advise |
| Untested promise | 21 | 21 continue |
| Mixed lint, page, stale file | 3 | 3 continue |
| Push race limit | 22 | 22 retry when the remote is observed moving |
| Publish lock | 3 | 3 wait for the other publisher |
| Conflict | 101 | 101 retry with fresh upstream evidence. The old edits are unavailable to decide stable overlap. |
| Live state | 5 | 5 unresolved |
| Test name cut off | 22 | 22 unresolved |
| Other | 6 | 6 unresolved |

The four behaviour findings counted under form were a proof restore check, two checks of static game state, and an inaccessible Mod Settings field. See the [mod-change refusal evidence](../2026-12-01-tweak-process/publish_door.md#e3-historical-refusals-real-catches-on-small-mod-changes-vs-false-refusals-measured). The two Alpha Biomes refusals, the old path lint and the truncated multi-check refusal lack a decisive case output. The [delta replay](../2026-12-01-publish-door-delta/one_page.md#refusal-replay) records the Alpha Biomes out-of-memory cases.

The result is 15 evidenced refusals. An unresolved row or persistent overlap can raise that figure. The temporary-repository checks exercise real publish, clean nightly checkout, generated repair and Git retry without requiring the original rejected commits.
