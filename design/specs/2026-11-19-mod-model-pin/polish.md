# Polish beside `design/specs/2026-11-19-mod-model-pin/boundary.md`

- `src/RimMandrake/rimflow/selftest_mod_model_pin.py:705` (outside review 2026-12-10): `tempfile.mkdtemp(prefix="mod_model_pin_world_")` is not removed in `finally:` (leaked temporary directory on exit).
- `design/specs/2026-11-19-mod-model-pin/boundary.md:82,86` (outside review 2026-12-10): `fable-builders-may-call-codex` still cites `t_fable_builders_may_start_subagents` (actually tested by `t_fable_builders_may_call_codex`), and `other-runs-keep-their-helper-rules` omits the 2026-12-01 fresh-judge-beside-game exception for the in-game driver that `selftest_mod_model_pin.py:690` checks.
