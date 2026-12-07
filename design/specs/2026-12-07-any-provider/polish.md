# polish: any-provider census

- risk: `run_alive.silence` reads only a Claude transcript; a Codex whole job has no sign of life but the 60 h hang guard. Could reuse `harness_transcript.find` once the unit-to-rollout link for jobs is measured (file: `src/RimMandrake/rimflow/run_alive.py`).
- record: `call_deadline_lint.py` reads RED 3 on `section_pointers.py` lines 69 and 77 on origin/main before this run; not touched here.
