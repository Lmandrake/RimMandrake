# Polish: repair at the refusal (a record; nobody takes lines from it)

- `maturation.launch_mod` refuses a visit that would drive an old JawaBench companion; it could deploy the companion in place (the repair run does it today).
- `cli._claim_cap_check` (FOCUS CAP) names no danger beside its number (rule: No limit without the danger it guards).
- Two NOTE conventions now exist for the same idea: `form_fault.repaired` ("NOTE (form, repaired)") and `principal.form` ("NOTE (form, waived for the …)"); one helper would do.
- `form_fault.owe_repair` keeps every done repair in state.json for its fingerprint; no pruning.
- `fault_repair_step` files a new item on each refused repair launch; `form_repair_step` reuses its filed item (a-refused-repair-launch-reuses-its-filed-item), the fault-loop one does not yet.
- `selftest_repair_at_refusal.py` leaves three `mkdtemp` folders on exit (`rerunrace_`, `rerunblocks_`, `cardlook_push_`) and `t_a_card_look_waits_for_the_push_of_its_commit` does not isolate `RM_CARDS_LOOK_STORE` (calls `os.makedirs` on the default store path without writing a file); clean the temp dirs in `finally` and isolate `RM_CARDS_LOOK_STORE`.
