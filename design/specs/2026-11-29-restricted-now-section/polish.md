# polish: the "Restricted now" section of MATURATION_NOW

- design/specs/2026-11-29-restricted-now-section/boundary.md: update line 5 (`set_pause` in `list_dispatch.py` was removed on 2026-12-11; `main` now stamps `since` in the control store) and note in ACCEPTS lines 28, 31, 42, and 45 that live holds, lane pauses/settings, role schedules, and stage switches now read from the control store unless an explicit file path is passed.
