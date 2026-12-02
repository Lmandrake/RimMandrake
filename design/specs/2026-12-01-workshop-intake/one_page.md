# Workshop ticket intake in the work run

The two December 1 efficiency audits identify the queue as the largest part of ticket lead time. The blind
audit measured that wait at 70% of lead time. Remove the handoff from Shape to Work and the separate old-ticket
onboarding brief. Keep the ledger split, its red check and its routes.

## Seven days of launch records

Counted Nov 24 17:21 through Dec 1 17:21 PST from the detached launch records and saved source briefs on
Archmagi and SteveDesktop. The unit names are disjoint between hosts. An attempt marked refused is excluded
from starts. Shape sizes are joined by the ledger event's `role_unit`.

| Launch path | Starts | Evidence of its purpose |
|---|---:|---|
| `list_dispatch.execute → list_shape.brief_text → roles/list_shape.md` | 280 | 55 briefs carried the pause clause limiting work that turned out to be game work to shaping. 14 units recorded a large split, which the lane treats as shape-only. These categories can overlap. Other Shape briefs allowed work in the same run. |
| `list_dispatch.onboard_step → launch_bundle_row → work_bundle.onboard_brief → roles/list_onboard.md` | 88 | The first line names the onboarding role. These runs re-read a home's old tickets and could also fix retained work. |

The records identify the launch class and explicit shape-only outcomes. They do not prove that every unit without a
landed fix did only intake. Four refused attempts remain outside the table.

## Change and acceptance

- Admit unshaped tickets as Work. Join compatible tickets by home and give a singleton the same intake instructions.
- Give the work run the current-code check first, then record the split with `rimflow shape`. Work the parts in the
  same run as far as the gates allow. The worker records the reason for a stale or wrong ticket and routes parts
  that need a decision. The program keeps the existing proof-based close paths.
- Give old eligible tickets the ordinary bundle work brief even when they are the only tickets of a home. Keep
  historical records readable and preserve holds, pauses and existing routes.
- Run `python3 src/RimMandrake/rimflow/selftest_workshop_intake.py` against the old and changed lane. The check
  exercises the live decision and execution entry points with fake launchers. It also exercises the ledger shape
  projection and route decision.
- Land the implementation and the matching rule text together. Run the affected checks and close the item against
  the published commit.

Skills: `skills/using-rimflow/SKILL.md`, `skills/clone-landing-commits/SKILL.md`, `skills/BY_WORK.md`.
