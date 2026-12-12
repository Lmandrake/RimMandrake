# Polish: repair at the refusal (a record; nobody takes lines from it)

- `maturation.launch_mod` refuses a visit that would drive an old JawaBench companion; it could deploy the companion in place (the repair run does it today).
- `cli._claim_cap_check` (FOCUS CAP) names no danger beside its number (rule: No limit without the danger it guards).
- Two NOTE conventions now exist for the same idea: `form_fault.repaired` ("NOTE (form, repaired)") and `principal.form` ("NOTE (form, waived for the …)"); one helper would do.
- `form_fault.owe_repair` keeps every done repair in state.json for its fingerprint; no pruning.
- `fault_repair_step` files a new item on each refused repair launch; `form_repair_step` reuses its filed item (a-refused-repair-launch-reuses-its-filed-item), the fault-loop one does not yet.
- `design/specs/2026-11-21-repair-at-the-refusal/boundary.md` (`a-raced-cert-rerun-publish-starts-again`) still says `test_table.json` alone, while `maturation_dispatch.rerun_derived` and `selftest_repair_at_refusal.py` (`t_a_stranded_stamp_commit_is_dropped_and_the_rerun_goes_on`) now also cover `evidence/red_seen.json` and dropping a stranded derived stamp commit; risk: a future reader checking the page against the code could misread `red_seen.json` handling as undocumented.
