# Workshop ticket intake

The working run uses these steps for each ticket before it fixes anything. For a bundle, record the outcome of
intake in its state file so a restart can pick up the remaining work.

<!-- BRIEF -->
First, read the ticket against current code. Read its prose, the files and rulings it names, and what changed
since filing. Run any existing acceptance check on the current build. Older tickets need stronger evidence.
For a ticket from before 2026-11-13, see its check fail today before doing its work. If it is stale or wrong,
drop it with the concrete reason (`rimflow drop {item} --reason "<reason>" --seat BENCH --publish`). If it is already fixed, close it
with the fixing commit and evidence. If the evidence is unreadable, record what is missing and leave it open.
Apply the worth-the-touch test before editing.

Record the shape of each retained ticket that has no recorded split or outcome check. A ticket whose filing shows
`TEST SCOPE:` (its `test_scope`) names a whole suite or no test: record its narrow check with `rimflow shape` before
the work, even when it has a check (`design/specs/2026-12-04-tests-name-their-part/boundary.md`). Give each part one
of:

- An outcome check that tests the need. Use `path-has:<repo path>::<text>`,
  `path-lacks:<repo path>::<text>`, or `cmd:<command>` (exit 0 for met, 1 for unmet). Include `fooled_by` with
  one concrete case that would pass the check while leaving the need unmet. See the check fail before the fix.
  A check names one test file or case, never a whole suite (`run_selftests.py --only <test>`, not the whole run).
  A part already met takes `holds_why` with its evidence.
- A route with `who`, `ask` and `resumes`. The answerer updates the split to record the answer.
  Use `owner` for one of the user's five acts or an ask supported by evidence.
  Use `conductor` for an act reserved to that window or a decision between goals.
  Use `judge` for an independent taste call. Use `review` for a look in a sitting with the user.

Write the split with `python3 src/RimMandrake/rimflow/cli.py shape {item} --parts '<json list>' --seat BENCH
--why "<work run or bundle ID>" --publish`. A check part uses `name`, `effect`, and `fooled_by`. A routed part
uses `name` and `route`, whose value is the object described above. Keep any parts and checks already recorded.
Repair any refusal the command names and run it again.

Then work the parts you can in this same run. Observe the user holds and pipeline stops, including after a home
or a requirement changes. If recording the split requires a home, write the home that the evidence supports first.
For a bundle member with an unresolved blocker, follow the Builder role's refusal or wait rule. For a singleton,
record a `LEFT OPEN:` note with the blocker and next act, or a dated wait. The written split
carries any routed part while you finish the independent parts.

A Conductor instruction carries the user's authority. Record the instruction with
`--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM` and put its text in `--why`.
