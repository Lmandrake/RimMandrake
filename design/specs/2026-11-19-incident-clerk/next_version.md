# NEXT VERSION: the incident clerk (one line each; never added to the current version's bars)

- In `incident.step`, `sane_quiet` reads true when any one metric is an event that went quiet, so an incident that
  mixes events with real metrics can climb while a real metric reads sane. The page promises only incidents whose
  metrics are all events (fresh read, 2026-11-29).
- An incident opened while a reading was out of band stays open while its alarm stays OPEN back inside the band
  (`m in bad` keeps it from reading sane); no promise says when such an incident closes (fresh read, 2026-11-29).
