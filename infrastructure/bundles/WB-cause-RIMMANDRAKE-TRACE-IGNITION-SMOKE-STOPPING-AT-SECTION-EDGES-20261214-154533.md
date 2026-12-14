# WB-cause-RIMMANDRAKE-TRACE-IGNITION-SMOKE-STOPPING-AT-SECTION-EDGES-20261214-154533

Member: RIMMANDRAKE_REPAIR_ARTBOARD_TEXTURE_CUTTING_SMOKE_AT_SECTIONS. Class: REAL. Outcome: fixed (closing).

## State (2026-12-14 08:56 PST)
- Cause: on RimWorld 1.7 (Waylith) Camera.Render() draws the queued draws in raw submission order; the frame sorts them.
- Fix e18fb82244 (JawaFrameOrderRender.cs; ArtboardRenderNow through it; shared RenderRectTexture), fresh reader's repair
  a0fd7b44c4 (sealed read, 4 findings repaired by the reader). Offline: selftest_artboard_capture.py (4 plants red),
  selftest_smoke_sections_reading.py.
- Live red at 41ce8c3faf (run 20261214T083006, Steve2), live green at 7f91abddee (run 20261214T085144, Steve2; 3 rows by
  reading, blast b t36 UNDECIDED 0.499 decided PASS by a fresh Opus judge's look). Evidence:
  design/concepts/ExplosiveKnockback/version/in_game/visit_6/evidence/ignition_smoke_seam_probe.md.
- Steve2 left up on the Ignition tier list (17 mods) with the companion at 7f91abddee; lock released.
