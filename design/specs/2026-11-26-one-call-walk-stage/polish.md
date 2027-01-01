# Polish: one-call walk staging

- `boundary.md` still names the retired judged look (`walk_look.py`, `look_stations.json`, `walk_look.site_check`,
  `walk_look.WALK_DECLARED`). That code is not on main: the declared interferers are judged by `walk_stage._stage` alone,
  with `site_watch.WALK_DECLARED` and the walk's `declared` rows.
