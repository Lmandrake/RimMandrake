# Polish: never refuse the Conductor (a record; nobody takes lines from it)

- `conductor_acts.cli_gate` still refuses the Conductor's own `--per-ruling` for a why under four words or a mindful act without `lost:`/`undo:`; left as is, because the five-acts ruling asks the mindful acts to name loss and undo (2026-11-21).
- `detached_helper.origin_gate` publishes the shard only for a principal; a helper still gets the printed command. The tool could repair it for every caller (2026-11-21).
- When `form_fault.py` (RIMMANDRAKE_REPAIR_AT_THE_REFUSAL_NO_STOP_FOR_UNTIED_SHOES) lands, its `refusal()` should ask `principal.form(what)` first and take route 1 (repaired, noted) for a principal, so every gate that uses it inherits this rule (2026-11-21).

## (fresh read, WB-pipeline-read-rimflow-20261128-092425, 2026-11-28)

- `design/specs/2026-11-21-never-refuse-the-conductor/boundary.md` Code line: it lists `maturation_hands.py fold` among the gates that ask principal.form, but `fold()` calls no principal (the behaviour is right; only the page line is wrong).
- risk: `src/RimMandrake/rimflow/maturation_hands.py` `_fold_his_words` reads owner_said only from the recorded act, so a hand_move recorded before acts carried owner_said never folds by itself (unmeasured: no hand_acts state on SteveDesktop).
- selftest_never_refuse_conductor.py t_real_ledger_unchanged: risk: a real-ledger write by another seat during the run
  turns this check red although the test wrote nothing (a false red, never a false green); compare only the shards'
  lines that carry this test's probe ids.
- src/RimMandrake/rimflow/principal.py: who() reads RIMFLOW_SEAT before AGENT_SEAT while conductor_window() reads AGENT_SEAT first, and the page says conductor_window answers through who (it does not call it).
