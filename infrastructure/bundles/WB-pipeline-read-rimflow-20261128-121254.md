# WB-pipeline-read-rimflow-20261128-121254

DONE (2026-11-28 ~05:30 PST). Eight fresh-reader tickets, folded to 12 files; all eight closed (done).
Reads: five Opus rm-builder readers (report-only); reports in
/mnt/d/ClaudeWork/scratch/rimmandrake/WB-pipeline-read-rimflow-20261128-121254/ (A-E). control.py was FLAGGED before.

Problems found (every one a page clause with no test that could go red; the code kept each promise). Each new check
was seen red on a planted fault and green on the real build (patches and logs in the scratch folder):
- dispatcher.py: the abort row of a launch systemd-run refuses (test in selftest_designer_stage.py) 4f1f639bccd3;
  stale comment 6d7d45f718ef. FLAGGED.
- selftest_never_refuse_conductor.py: the LIVE-holder resume check read a dead holder; scope-stop switch lift
  untested. 6e9043706756, polish e476181c8dfe. FLAGGED.
- selftest_control.py: failed timer disarm; write-now --publish; account end's own 300 s deadline. b556762fa5f1,
  polish cda4e6a08db9. FLAGGED.
- selftest_check_once.py: socket, /proc, folder-by-descriptor cases; checks.unnamed_why. 99e3724ab50b, polish
  208cb3160a5a. FLAGGED.
- selftest_maturation_record.py: the result's aside; the raise on an unlistable work tree. 58a4c16a4268, polish
  524e9d7427dd. FLAGGED.
Nothing significant (mark-clean): designer_stage, selftest_left_open_continue, selftest_run_seconds, pipeline_pause,
mod_owner_hold, new_machinery_review. Docstring and message polish of pipeline_pause/mod_owner_hold 372ffb653a37.
Review records b6e5dd61d997. Context after the last group: about 200k of 1M (GO ON).
