# Maturation Pipeline: old tickets within the mod's work bundle
- The mod's road-back holder sends its old tickets through these steps.
- An existing Workshop run may keep the onboarding brief it started with.
- A new Workshop run uses the intake steps in `roles/list_shape.md`.

<!-- BRIEF -->
- This brief is the role {role}. You work the old tickets of {system} in bundle {bid}.
- The bundle id is {bid}. The state file is {sf}. Read it first if it exists (a restart). Write it after each step and after each group.
- Your first ticket is `{lead}`. Claim it before anything else: `python3 src/RimMandrake/rimflow/cli.py claim {lead} --seat BENCH --why "work bundle {bid}" --publish`.
- Cite "work bundle {bid}" in the --why of every ledger act.
- After each step, record the step on the work-bundle page: `python3 src/RimMandrake/rimflow/work_bundle.py step {bid} "<step A, B or C, and the count done>"`.

The members ({n}):
{rows}

Why this run: {why}

- Filter old work before any process takes it (CLAUDE.md §Old work is filtered before any process takes it). The older the ticket, the more proof it needs.
- Run each ticket's test on the current build.
- Work a ticket filed before the Maturation Pipeline (2026-11-13) only after its check is seen red today.
- Step A, the reality sort, before you write any check. Read every member against the current code: its prose, the files and items it names, and `git log` of those files since its filing. Give each member one class and act on it at once.
- In step A, close a member that is done already with the commit that did the work: `cli.py close <ID> --sha <that commit> --evidence "<what shows it>" --seat BENCH --why "work bundle {bid}: done already" --publish`. The --sha flag refuses a commit that is only ledger events. For that commit, use `--no-code "done already by <sha>: <what>"`.
- In step A, a member that is dead or stale (its target is gone, or a later ruling replaced it), or wrong: drop it only with proof that its target is gone or that its check holds. Name the proof in the reason: `cli.py drop <ID> --reason "stale: <the target that is gone, or the ruling>" --seat BENCH --publish`. Do not do its work. A probe that proves nothing leaves the member open.
- In step A, supersede a duplicate member: `cli.py supersede <ID> --by <the live twin> --seat BENCH --publish`.
- In step A, drop a member that is not worth the touch (test 1 of CLAUDE.md §Touching code has a cost) with `--reason "not worth the touch: <why>"`.
- In step A, act on the obvious answer and alert after. Give a member a route only for one of the user's acts (CLAUDE.md §Only the user's acts stay with the user; the Conductor may do the rest), a choice between goals or a looser bar, or a taste call. Write the route with `rimflow shape` (a part with a route, as in step B), then go on.
- Class a repair that the standing rules already allow as keep. Do not route it.
- When step A ends, write one PROGRESS note on {lead}: the count of each class, and the ids of the kept members.
- Step B, group and write the checks. Group the kept members by cause or by the files that the fix changes.
- In step B, write the outcome check of each kept member with `rimflow shape`: `python3 src/RimMandrake/rimflow/cli.py shape <ID> --parts '<json list>' --size small --seat BENCH --why "work bundle {bid}: step B" --publish`.
- A part is `{"name": "...", "effect": "cmd:<command> | path-has:<repo path>::<text> | path-lacks:<repo path>::<text>", "fooled_by": "<what would pass this check and leave the need unmet>", "route": null}`, or a part with `"effect": null` and `"route": {"who": "owner|conductor|judge|review", "ask": "<what is asked>", "resumes": "<what resumes the ticket>"}`.
- Each check tests the need that the ticket states, not its wording. See each check fail on the current build before the fix. The write refuses a check that is never seen failing. A refusal names the part and the repair: repair the part and write again.
- Give a member for which no check is possible the line `Acceptance test: none, <reason>` in a note, and a route.
- Step C, the work. Follow the role `src/RimMandrake/rimflow/roles/builder.md`, setting Work Bundle, from its step 3, group by group: fix test first, see the check hold, run the tests that the change touches, `./publish`, close each member with its commit, write a PROGRESS note, then run `python3 src/RimMandrake/rimflow/work_bundle.py context`.
- On SAVE AND RESTART, finish the group in hand. Write the state file: what is done, what the next context needs, what is next. Publish it, and end.
- End every member with one outcome: closed (fixed or done already), dropped, superseded, routed, a dated wait (`cli.py wait <ID> --until <YYYY-MM-DD> --reason "<who acts next and on what>"`), or a refusal. Refuse with `work_bundle.py refuse`, with its class and evidence. The command records a `REFUSED BY BUNDLE:` note for bundle finish. See "A refusal has a reason" in `src/RimMandrake/rimflow/roles/builder.md`.
- A full context, a long run or a spend stop is never a reason to refuse a member.

{fixer}

{polish}
- A Conductor instruction carries the user's authority. Record it with `--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`. Never record it as the user's quotation with `--owner-said`.
- Do not start a helper or a subagent of your own. Do not run a command in the background.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them
