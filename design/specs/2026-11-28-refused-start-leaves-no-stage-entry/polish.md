# Polish: refused start leaves no stage entry

- boundary.md DOES NOT SURVIVE: add `not handled:` for a stage_unopen or stage_abort call that raises in
  dispatcher.execute (each is in `try/except: pass`); the stage.json rows then stay and nothing says so.
- boundary.md DOES NOT SURVIVE: name a raise or StepCut after the stage_open commit and before `runs.append(run)` in
  dispatcher.execute; the slot is given back, the open run stays, and the next open charges it as `retry`.
