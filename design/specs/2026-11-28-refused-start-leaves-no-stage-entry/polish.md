# Polish: refused start leaves no stage entry

- boundary.md DOES NOT SURVIVE: add `not handled:` for a stage_unopen or stage_abort call that raises in
  dispatcher.execute (each is in `try/except: pass`); the stage.json rows then stay and nothing says so.
- boundary.md DOES NOT SURVIVE: name a raise or StepCut after the stage_open commit and before `runs.append(run)` in
  dispatcher.execute; the slot is given back, the open run stays, and the next open charges it as `retry`.
- boundary.md PROMISES: the refusal wording names control-store and systemd-run refusals only; the code also unopens a
  role_clones.MAKING refusal. Add the word.
- boundary.md: "What the open settled for an earlier run (a `retry` charge) stays" has no test that starts from an
  unclosed earlier run (selftest_designer_stage.py t_a_refused_start_leaves_no_stage_entry starts from a fresh init).
