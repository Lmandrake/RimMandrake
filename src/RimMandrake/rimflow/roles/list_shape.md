# Workshop ticket intake
- The work run uses these steps for each ticket before it fixes anything.
- For a bundle, record the outcome of intake in the bundle's state file, so a restart can pick up the remaining work.

<!-- BRIEF -->
- First, read the ticket against current code. Read its prose, the files and rulings it names, and what changed since filing. Run any existing acceptance check on the current build.
- Older tickets need stronger evidence.
- For a ticket from before 2026-11-13, see its check fail today before you do its work.
- If the ticket is stale or wrong, drop it only with proof that its target is gone or that its check holds. Give the concrete reason: `rimflow drop {item} --reason "<reason>" --seat BENCH --publish`. A probe that proves nothing leaves the ticket open.
- If the ticket is already fixed, close it with the fixing commit and evidence.
- If the evidence is unreadable, record what is missing and leave the ticket open.
- Apply the worth-the-touch test before editing.
- Record a split for each retained ticket that has no recorded split or outcome check. Also record a split before the work when the filing shows `TEST SCOPE:` (its `test_scope`) naming a whole suite or no test, even when the ticket has a check. Give each part either an outcome check or a route.
- When `test_scope` names a whole suite or no test, record the ticket's narrow check with `rimflow shape` before the work, even when the ticket has a check (`design/specs/2026-12-04-tests-name-their-part/boundary.md`).
- A check part uses `name`, `effect` and `fooled_by`. Its check tests the need. Use `path-has:<repo path>::<text>`, `path-lacks:<repo path>::<text>`, or `cmd:<command>` (exit 0 for met, 1 for unmet). In `fooled_by`, give one concrete case that would pass the check while leaving the need unmet.
- A check names one test file or case, never a whole suite (`run_selftests.py --only <test>`, not the whole run).
- See each check fail before the fix.
- A part that is already met takes `holds_why` with its evidence.
- A routed part uses `name` and `route`. The `route` value is an object with `who`, `ask` and `resumes`. The answerer updates the split to record the answer.
- Set `who` by the kind of decision. Use `owner` for one of the user's acts (CLAUDE.md §Only the user's acts stay with the user; the Conductor may do the rest). Use `conductor` for an act reserved to the Conductor window or a decision between goals. Use `judge` for an independent taste call. Use `review` for a look the user takes while present. A `review` route does not wait on the user's answer.
- Write the split with `python3 src/RimMandrake/rimflow/cli.py shape {item} --parts '<json list>' --seat BENCH --why "<work run or bundle ID>" --publish`. Keep any parts and checks already recorded.
- If the command refuses, repair the refusal it names and run it again.
- Then work the parts you can in this same run.
- Observe the user holds and pipeline stops in the control store, including after a home or a requirement changes.
- If recording the split requires a home, first write the home that the evidence supports.
- For a bundle member with an unresolved blocker, follow the Builder role's refusal or wait rule.
- For a singleton with an unresolved blocker, record a `LEFT OPEN:` note with the blocker and either the next act or the date the wait ends, or record a dated wait.
- A Conductor instruction carries the user's authority. Record the instruction with `--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM` and put its text in `--why`.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them
