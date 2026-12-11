# Job: make the fixes of the waste read of list_dispatch.py, one landing for each fix

You are a worker of the Conductor (Troubleshooter mode). Start no worker of your own.
The user's order of 2026-12-11: "Yes to everything you've said so far. Shared ledger scan."
Log ledger writes with `--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM` and this job's first line in `--why`.

Read first, by path: `design/specs/2026-12-11-waste-reads/list_dispatch.md` (the findings, with numbers and line numbers),
`design/specs/2026-11-23-list-dispatch/boundary.md` (the promises), `src/RimMandrake/rimflow/roles/code_review.md`
(the section "Waste and rot" is the method), `skills/clone-landing-commits/SKILL.md`.
You run on SteveDesktop. The records of Archmagi are read with `ssh mandrake@archmagi-wsl`. A record that reads empty
here is COULD NOT LOOK, not a zero.

## The fixes, in this order

1. A dry tick writes nothing: pass `--admit` to `work_router.py plan` only on an applied tick. The page promises `a-dry-tick-writes-nothing` and the read saw it broken.
2. No router child when the bundle list is empty and `router.waiting_starts` is off. Keep the child while the waiting state holds a frozen review unit.
3. Read the family switch before `host_facts`, `_pool`, `account_gate` and the router, so a switched-off lane gathers nothing for launches.
4. Run `tick` inside `tick_scope.scope()` and give `visit_first.Waits` a `ledger_fn` made from `w.items`. `tick_scope.py` landed at 9c1f6feefcf; read its page `design/specs/2026-12-11-dispatch-tick-reads/boundary.md` and change neither that file nor `ledger_index.py`, `model.py`, `maturation.py`, `maturation_dispatch.py` or `maturation_now.py`: another worker is live on them.
5. Reap skips the run records that `RECORD_CACHE` already says ended.
6. `host_facts` asks for the account only; `_pool()` uses cached sizes and asks only when a row would take an Archmagi slot; `readiness_texts` uses one `git log` and one `git status`.
7. `handoffs.jsonl` is read once a tick and passed on; no empty ticket entry is written to `state.json`; `overlay` skips `live()` for a finished bundle.
8. Delete the dead code and the stale requirements that the page names (`ENDLESS_END`, `other_live`, the four unused parameters, `GAME_LIFT`'s old text, the file-based pause writers and their branch, the `"enabled": false` offer in the unit file), with their tests.
9. `pac()` uses `ZoneInfo("America/Los_Angeles")`.
10. One gate function for "is a ticket ready" that `ready_bundles` and `_decide` both call, and one room function. Do this one last. If the two deciders give different answers today on a real row, keep the answer of `_decide`, and name the row in the commit.

Do NOT build a current-state index for each ticket. The Conductor decides its design.

## For each fix

- Test first: red, then green. For a waste fix the test shows the same decisions on a recorded tick and a lower count (ledger reads, process starts, records opened).
- A fix that changes which tickets start, or when, is not a waste fix: stop it and report it. Fix 10 is the one exception, by the rule above.
- Land each fix alone with `./publish` in its own Bash call. Each new subprocess call takes `timeout=` with its danger named.
- Remove before you add: no new cache, limit or store where a deletion or one shared read does the job.
- After the last landing, run `python3 src/RimMandrake/rimflow/fresh_reader.py read --fix <sha> <paths>` once for the changed code files.

## End condition

All ten landed, or each one not landed named with its cause. Then time one dry tick with the lane off and one with the
lane on inside the probe (the page's probe is at `D:\ClaudeWork\scratch\list_dispatch_waste_read\probe\probe.py`), and
give both next to the page's 46 s and 96 s. Your last message: one line for each fix (sha, the count before and after),
the two tick times, the fresh reader's line, and what you saw and did not fix. Then end.
