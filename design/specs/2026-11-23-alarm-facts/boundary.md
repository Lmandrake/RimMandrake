# BOUNDARY: alarm incident packet and slow-rise program answer (`incident_packet.py`), Design Version 0.1.0

Code: `src/RimMandrake/rimflow/incident_packet.py`, `src/RimMandrake/rimflow/selftest_incident_packet.py`, and the alarm packet wiring (`alarm_packets`, `packets` in `prompt`) in `src/RimMandrake/rimflow/role_launch.py`.

Item: `RIMMANDRAKE_GATHER_ALARM_FACTS_BY_PROGRAM_MOST_END_ACKED`. Extends `design/specs/2026-11-19-incident-news-and-program-routes/boundary.md` without repeating its clock-aging or revisit-news rules. Acceptance: `design/specs/2026-11-23-agent-work-to-code/acceptance/rank9_alarm_facts_accept.py`.

Offline simulation: **yes**. Every promise is tested offline on synthetic readings, routes, fake readers (including hanging and raising readers), and a temporary repository source file, with no live `ops_watch` directory or model call required.

## ACCEPTS

- **a-metric-and-facts.** `packet(metric, facts)` takes a non-empty metric name and a `facts` mapping with keys `definition` (`{"text", "source"}` or `None`), `readings` (`[{"t", "v", "m"}]` or `None`), `owner_of_cause` (`str` or `None`), `last_acts` (`[{"ts", "text"}]` or `None`), and `now` (Unix epoch). `None` means the part could not be read; `[]` means it was read and is empty.
- **a-route-definition.** `answer(metric, facts, route)` takes a metric, `facts`, and a route dict with `route` (`"program"` or `"role"`), optional `band` (`{"min", "max"}`), optional `max_age_s` (seconds), and optional `slow_rise` (`{"days", "share"}`).
- **reader-callables.** `gather(metric, readers, deadline_s=20)` takes a metric name, a mapping of `{part_name: zero_arg_callable}`, and a positive deadline in seconds.

## DOES NOT SURVIVE

- **a-rise-below-the-route-share.** A gradual rise inside the band that stays below the route's `slow_rise.share` of the band width across `slow_rise.days` is answered by the program until it crosses that share or leaves the band.
- **a-missing-live-ops-dir.** Default live readers (`default_readers`) return `None` for any file that is missing or unreadable on disk; the packet records each unread part in `could_not_look` and `answer` sends the alarm to the agent.
- **an-event-only-incident-before-its-row.** An unjournalled incident that no standing reading shows (a signal event) has its packet under the id, with each part marked as not read.
- **a-hung-reader-thread.** A Python callable that ignores interrupts cannot be forcibly killed in-process; `gather` runs each reader on a daemon thread and returns `None` for any reader still running at `deadline_s` so the caller never hangs.

## LIMITS

- `DEFAULT_DEADLINE_S = 20.0`. Danger: a hung reader blocks alarm launch and delays alerting. Evidence: `rank9_alarm_facts_accept.py` contract specifies `deadline_s=20` for `gather`, and local file/code reads finish in under 1 s; a reader that exceeds `deadline_s` yields `None` and the alarm goes to the agent.
- `MAX_READINGS_SHOWN = 12` and `MAX_ACTS_SHOWN = 6` in packet rendering. Danger: an unbounded series or history bloats every alarm brief's context window (2026-11-23 census: 1,048 turns reading definitions and series). Evidence: 12 recent readings cover a 7-day daily window with slack and 6 acts match `incident.ack_quotes(n=6)`.

## PROMISES

- **a-slow-rise-calls-the-agent.** When readings over the route's `slow_rise.days` window rise by at least `slow_rise.share` of the band width while remaining inside the band, `answer` returns `("agent", why)` naming the rise.
- **could-not-look-calls-the-agent.** When readings are `None` (unreadable), `[]` (empty), not `MEASURED`, non-numeric, or older than `max_age_s`, `answer` returns `("agent", why)` with distinct causes for unreadable (`could not look`) vs empty (no `could not look`).
- **the-definition-comes-from-the-code.** `read_definition(metric, repo)` reads the metric's definition and `path:line` source directly from Python code (`src/RimMandrake/Utils/ops_watch.py`), never from a prose doc page or live settings file; when absent in code it returns `None`, and `packet` includes the definition text and code line when present or marks `definition` in `could_not_look` when `None`.
- **steady-fresh-in-band-answered-by-program.** When the route is `"program"` with a valid `band`, and the latest reading is `MEASURED`, inside the band, younger than `max_age_s`, and shows no slow rise across `slow_rise.days`, `answer` returns `("program", why)`.
- **out-of-band-or-role-route-calls-the-agent.** When the latest reading is outside the band, when the route has no band, or when `route` is `"role"` (or anything other than `"program"`), `answer` returns `("agent", why)`.
- **packet-holds-facts-and-blank-agent-lines.** `packet` includes the metric, definition with code line, readings with ages, owner of cause, and last acts; marks `None` parts in `could_not_look` while leaving empty `[]` parts out of `could_not_look`; and leaves `Plan:` and `Trigger:` lines blank for the agent to write.
- **no-spend-reaches-the-agent.** Human-written text in `last_acts` (and `owner_of_cause`) is passed through `spend_talk.strip` so dollar amounts, token budgets, and spend figures never appear in the packet text.
- **reader-deadline-returns-none-on-hang-or-error.** `gather` runs readers concurrently within `deadline_s`; any reader that raises an exception or exceeds `deadline_s` yields `None` for its part while healthy readers return their values inside the deadline.
- **alarm-launch-brief-carries-packet.** `role_launch.prompt` places gathered incident packets in the brief of an `alarm` launch with blank `Plan:` and `Trigger:` lines and no spend text, and `alarm_packets` never raises when a metric or ops folder cannot be read.
- **an-incident-key-packets-its-metric.** For an alarm key `incident:<id>#<n>`, the packet is that of the metric the incident opened on (`told.jsonl`), never of the id.
- **an-incident-not-yet-journalled-packets-its-metrics.** When `told.jsonl` holds no row yet for the incident (the brief is built before the tick writes it), the packets are those of the bad readings whose route cause is the incident id's cause, never of the id.
