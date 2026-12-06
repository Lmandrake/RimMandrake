An edit to text that judge_beside.py::prepare,look reaches resets EVERY calibration row whose brief field names it, not only the rows a ticket lists: on 2026-12-05 the rows art and walk_brief (calibrated 40 minutes earlier) also went UNTESTED. Before such a landing, list the rows with grep -l 'judge_beside.py::prepare,look' infrastructure/state/judge_calibration/*.json and recalibrate all of them in the same sitting.
item: RIMMANDRAKE_READ_HOMED_MOD_IN_JUDGE_ROOM_DEPLOY
home: design/RimMandrake/standing_rulings.md
