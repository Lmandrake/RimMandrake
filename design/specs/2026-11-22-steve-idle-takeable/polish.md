# Polish beside `design/specs/2026-11-22-steve-idle-takeable/boundary.md`

- `src/RimMandrake/Utils/ops_watch.py` `c_steve_takeable`: when one mod's owner hold cannot be read while another mod has a takeable check waiting, the point reads MEASURED `waiting`, not UNMEASURED (the waiting count is real).
