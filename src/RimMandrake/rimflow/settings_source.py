"""Route fleet settings readers to a named input tree in test processes."""
import os
from pathlib import Path

if __package__:
    from .test_process import under_test
else:
    from test_process import under_test

SOURCE = Path(__file__).resolve().parent.parent
PIPELINE_FIXTURE = SOURCE / "rimflow/fixtures/settings"
SETTINGS = frozenset({
    "rimflow/dispatcher_schedule.json", "rimflow/list_dispatch.json", "rimflow/maturation_dispatch.json",
    "rimflow/mod_owner_hold.json", "rimflow/alarm_routes.json", "rimflow/raid_pause.json",
    "rimflow/red_dispatch.json", "rimflow/host_work_switch.json", "rimflow/quiet_scan.json",
    "rimflow/run_rules.json", "rimflow/testing_policy.json", "rimflow/owner_pause.json",
    "rimflow/item_exam.json", "rimflow/stage_dispute.json",
    "Utils/ops_watch_rules.json", "Utils/slot_rules.json",
})
SETTINGS_NAMES = frozenset(Path(path).name for path in SETTINGS)


def settings_path(path):
    """Keep a caller's explicit sandbox path. Give the pipeline test suite its frozen settings input."""
    if not isinstance(path, (str, bytes, os.PathLike)):
        return path
    source = Path(os.fsdecode(path))
    if source.name not in SETTINGS_NAMES or not under_test():
        return path
    source = source.resolve()
    if not source.is_relative_to(SOURCE):
        return path
    relative = source.relative_to(SOURCE).as_posix()
    if relative not in SETTINGS:
        return path
    fixture = PIPELINE_FIXTURE / relative
    return fixture if isinstance(path, os.PathLike) else str(fixture)
