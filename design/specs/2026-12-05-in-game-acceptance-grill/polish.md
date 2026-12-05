# Polish lines found by the adversary's read of in-game acceptance (2026-12-04)

- `src/RimMandrake/rimflow/rerun_relation.py`: an edit of a check's own scene functions reads as "changed only in parts it does not reach" (0cff8e86 changed `decide` and `_lethal` of `sc_breathing.py`, and sc_breathing reads untouched; 25 of 25 scene-only commits touch 0 checks in `experiments/exp_a_relation_replay.py`). risk: a row made by an older, looser check still counts after the check is tightened, if no other part of the stage sends the row back.
