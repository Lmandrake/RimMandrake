# Polish: the stage ceiling's spend count

- record: an ended run that started but holds no measured tokens or dollars still counts its launch cap
  (`maturation_dispatch.view_tokens`; page ACCEPTS, the-status-page-boxes). The probe of 2026-12-04 found such runs only
  before 2026-11-29 (ExplosiveKnockback 4+5, Pyrelands 3 and 6), when remote runs lost their spend
  (`selftest_remote_run_spend.py` fixed that); none on any mod's current stage. Not worth the touch now (CLAUDE.md
  test 1). If one appears on a current stage, the choice is the cap as an upper bound or an UNMEASURED reading that
  the gate must then handle (RIMMANDRAKE_FIX_STAGE_CEILING_READS_SPENT_AT_NINE_MILLION_REAL).
- `design/specs/2026-11-19-stage-ceiling/boundary.md`: LIMITS line 75 still points to `src/RimMandrake/rimflow/maturation_dispatch.json` for `stage_ceiling_tokens` (moved to `control.db` as `mod_pipeline.stage_ceiling_tokens` in `control_settings.py`), and line 105 says `polish.md` is `(none yet)` although `polish.md` exists beside the page.
