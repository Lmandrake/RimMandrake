"""removed_readings.py - the Ops readings that were taken out on purpose, in one place.

ops_watch.py keeps the last time of every key for good, so a key whose collector is gone reads "silent" on every pass and
its open alarm never clears. A key named here reads neither: ops_watch.andon raises no silent flag for it, run_alarms lets
its alarm leave, ops_memory calls it retired, and incident.py lets an incident that holds it close. Whoever takes a reading
out of a collector adds its key here in the same change. Tests: selftest_ops_watch_removed_key.py.
"""
import fnmatch

# relentless: the retired tick's belt, 2026-11-18; plan: the retired Producer's daily list, 2026-11-23; tokentalk: no seat or
# role left to measure, 2026-12-11
FAMILIES = ("relentless", "plan", "health", "tokentalk")
# keys (fnmatch patterns) taken out of a family that still runs. From maturation.* on: readings of the old pipeline's ticks
# and of the Guardian test lane, all stopped on 2026-12-27
KEYS = ("companion.grant_hours_left",
        "maturation.ingame_visit_*", "maturation.idle_owed_max_min", "maturation.paused", "maturation.stalled",
        "maturation.list_*", "maturation.hand_acts_overdue", "maturation.needs_conductor", "maturation.tick_peak_mb",
        "queues.testq.*", "queues.designer.*",
        "steve.unowned_stall_min", "steve.incident_unclaimed_min", "steve.idle_with_takeable_min",
        "steve.fault_min", "steve.state", "production.G1")      # read from the steward's steward.json


def removed(key):
    """True for a key whose reading was taken out on purpose."""
    return key.split(".", 1)[0] in FAMILIES or any(fnmatch.fnmatchcase(key, p) for p in KEYS)
