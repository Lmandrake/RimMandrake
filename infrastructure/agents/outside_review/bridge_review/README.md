# Bridge & Companion Deep Code Review

Read-only deep code review of the Bridge Python client/scene/driver/orchestration layer and the Bridge C# companion (`JawaBench.BridgeTools`, 194 `.cs` files / 467 `[Tool]` methods), conducted overnight on **Work Desktop** (`2026-12-01 01:46 AM PST`, session `347e25ee-32c3-4c4c-bf8c-10491d828bf8`).

Extracted and committed verbatim on branch `outside-review/BRIDGE_COMPANION_DEEP_REVIEW` for Conductor review. No Bridge or Companion source files were modified.

## Files

| File | Scope | Lines | Bytes |
| --- | --- | ---: | ---: |
| `00_synthesis.md` | Synthesized findings across Python & C# (significant bugs vs. low/no-impact) | 246 | 41165 |
| `01_python_control_orchestration.md` | Bridge Python Control & Orchestration Audit (12 Files) | 619 | 46640 |
| `02_python_driver_scene.md` | Bridge Python Driver & Scene Library Audit (8 Files) | 324 | 33231 |
| `03_csharp_tick_scene_vitals.md` | Bridge C# Companion Audit: Ticking, Scene Runner, Vitals, Wait, Calm Profile & Hook-Guard | 166 | 23081 |
| `04_csharp_tps_watchdog_events.md` | Bridge C# Companion Audit: TPS Sampler/Profiler/Watchdog, Probes, Events & Diagnostics | 200 | 27846 |
| `05_csharp_high_traffic_tools.md` | Bridge C# Companion Audit: High-Traffic Tools (194 Files / 467 Tools) | 109 | 20313 |
