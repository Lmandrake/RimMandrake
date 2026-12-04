# WB-cause-RIMMANDRAKE-DIAGNOSE-WHY-CUT-DEF-AND-UNBUILT-MOD-REACHED-LIVE-TESTS-20261204-132559

State: waiting on the Conductor. 1 member, 0 closed.

- `RIMMANDRAKE_CHARGE_PUBLISH_ONLY_ITS_OWN_CHANGE_STALE_RECORDS_REFRESH_AT_TIP`: step A keep (code at bdc15e7372bf; the
  owed refresher runs on SteveDesktop; the fetch-race retry landed at 28887827c2). Step B shaped at 6999802494: four
  parts hold (`selftest_publish_delta.py` green; timer active, reading.json 370 tests at the tip, red []; the
  FETCH_RACE_WORDS retry; LEGACY_PIPELINE_SELECTION). The fifth part, a replay median of 40, is routed to the Conductor:
  it conflicts with "every reader of X runs". The function-level floor has a median of 41 against 91 at file level, and
  the live door median was 29 on 2026-12-04 (replay-2026-12-03.md at 57960fcaff9c, last section;
  function_level_floor.py). No code changed in this run, so no fresh read is owed.

Next: the Conductor picks (1) close on the every-reader clause plus the live width, or (2) a function-level selector
ticket; see the route on the item.
