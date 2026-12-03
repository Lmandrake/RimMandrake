# polish: stages are report cards

- `src/RimMandrake/rimflow/judge_beside.py` `run_card_remediation.record_event` writes no `unit` on its judge_loop
  record, so `maturation_dispatch.look_end` matches the tick's card look by time (the newest record at or after its
  launch). risk: a blind look run by hand on the same mod after the tick's launch would be read as the tick's look's
  end. Add `"unit": os.environ.get("RM_ROLE_UNIT")` with the next edit that resets the `blind_round` calibration anyway;
  `look_end` already prefers a unit match. A code edit of that file alone resets the calibration (a paid run).
