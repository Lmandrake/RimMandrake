# Polish: bundle refusals and router alarms

- `src/RimMandrake/rimflow/list_dispatch.py` (`safe_router_answers`, `apply_bundle_park`): calling `SC.check_facts(..., now)` with default `starter` returns `ordered` before checking blocks or waits. risk: a ticket ordered to Codex or Gemini that is also blocked or waiting gets a duplicate park or an unsettled router alarm.
- `src/RimMandrake/rimflow/selftest_handoff_record_bundle.py` (`t_a_router_alarm_about_a_closed_parked_or_started_ticket_is_settled`): calls `router_alarms` and `router_alarm_answers` directly without `safe_router_answers` or `tick`. risk: removing `safe_router_answers` from `gather` leaves the test green while router alarms stay unsettled.
