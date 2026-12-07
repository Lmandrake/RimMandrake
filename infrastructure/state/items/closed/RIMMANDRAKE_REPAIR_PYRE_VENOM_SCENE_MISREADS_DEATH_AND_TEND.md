# RIMMANDRAKE_REPAIR_PYRE_VENOM_SCENE_MISREADS_DEATH_AND_TEND

Pyrelands sc_flamefang_venom (chain `flamefang_venom`, src/RimMandrake/Pyrelands/validation.py) gave no counted
verdict in two runs on ArchBig (visit 1 share run, 2026-11-29, build 494ce0c1f0, tier pyrelands):

- run 1: `venom_wait_out` UNMEASURED "the wait-out colonist was never envenomed": its biter RM_Flamefang82800 stayed
  alive 6030 ticks beside the drafted subject and never bit (visit 3 saw the same symptom).
- run 2 (under the read-only wrapper visit_1_share_archbig/scripts/venom_watch.py): `venom_wait_out` FAIL "died of
  RM_FlamefangVenom by day 2". The corpse reads BloodLoss 1.0, a fresh flamefang Bite on the right arm, and
  RM_FlamefangVenom 0.649, below its lethalSeverity 1.0. The venom did not kill. The scene cleared the first bite
  (clear_probe_1.log shows that a cleared bite stays cleared), so a second bite came during the ten days.
- run 2: `venom_tended_vs_untended` FAIL in hour 1 only: tended rise 0.0149 against untended 0.0140; hours 2-6 read
  0.0103-0.0111 against 0.014-0.0152; tendEndedAfterTicks 2520. The tend acted inside hour 1, after read 0.

Evidence: design/concepts/Pyrelands/version/in_game/visit_1_share_archbig/evidence/ (run_flamefang_venom.log,
run_flamefang_venom_watch.log, venom_watch_watch.jsonl, clear_probe_1.log, bite_probe_2.log).

## refs
file: src/RimMandrake/Pyrelands/validation.py
file: src/RimMandrake/Pyrelands/selftest_pyrelands_venom_staging.py
tier: pyrelands

## spec
Repair the scene, not the mod: the wait-out reads its dead subject's hediffs and calls a death the venom's only when the
venom stood at or above its lethalSeverity (else UNMEASURED, the cause named); the wait-out subject is kept from a second
bite (the biter's kind cleared from the map, or the subject watched for new wounds each day); the wait-out biter that
does not bite in its window is named (its job each poll); the tended series starts at the tended state of the hediff,
not at the end of the doctor's job.

## verify
`python3 src/RimMandrake/Pyrelands/selftest_pyrelands_venom_staging.py` holds a case `wait_out_death_cause` (red on the
current check, green on the fix); then sc_flamefang_venom on a fresh site reload reads PASS live, and a planted wrong-tend
run (PYRE_PLANT_VENOM_TEND_WRONG_PATIENT=1) reads venom_tended_vs_untended FAIL.

## criteria
- the case wait_out_death_cause exists and passes
- sc_flamefang_venom PASS live on the fixed check, its planted fault FAIL
