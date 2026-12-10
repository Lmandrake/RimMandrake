# WB-game-mod-settings-20261210-092214

State: working. 1 member.

- `SETTINGS_KIT_BUILD_GREY_SWITCHES_AT_LAST`: class REAL (one live criterion left). A1 holds (selftest_settings_kit.py and
  selftest_settings_screens.py PASS 2026-12-10; GSS both tabs and Pyrelands wired). A2 validated 2026-10-24. A3 (Reset all
  asks, Go back is a no-op, Confirm resets both GSS tabs) had no live reading for the Overhead tab. Shaped (3 parts,
  93feed89bd). Instrument landed at c67693aa55: `src/RimMandrake/GimmeSomeSlack/live_probes/gss_reset_all_live.py` and its
  fake-bridge selftest `selftest_gss_reset_all_live.py` (planted faults read red). Lane job J20261210T094101Z-9f80f3
  (mods__base, GimmeSomeSlack deployed) submitted from the Archmagi scratch clone ~/rm/scratch/UNKNOWN/skit-a3-slim.

Next: read the job's result; on PASS record verify --criterion A3 and close.
