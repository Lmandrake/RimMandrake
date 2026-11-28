# Polish beside `design/specs/2026-11-22-steve-idle-takeable/boundary.md`

- `src/RimMandrake/Utils/ops_watch.py` `c_steve_takeable`: when one mod's owner hold cannot be read while another mod has a takeable check waiting, the point reads MEASURED `waiting`, not UNMEASURED (the waiting count is real).
- `infrastructure/stevedesktop/sync_test_mods.py` --sites (fresh read 2026-11-28): not handled: an ssh failure inside push_file during site_saves raises, so def_settings does not run that tick (exit 1; the 30 min retry covers it).
- `infrastructure/stevedesktop/sync_test_mods.py` def_settings (fresh read 2026-11-28): when ArchBig itself holds no Cherry Picker settings file, the copy reads 'unread' (exit 2, could not look) instead of "nothing to ship".
