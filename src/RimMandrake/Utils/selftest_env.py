#!/usr/bin/env python3
"""selftest_env.py — the one clean environment builder for every selftest runner.

Boundary page: design/specs/2026-12-25-selftest-clean-env/boundary.md.
Item: RIMMANDRAKE_ISOLATE_EVERY_SELFTEST_FROM_ALL_LIVE_STORES.

Every runner (run_selftests.py, publish.py / publish_ejected_repair.py, tip_check.py) starts each selftest with:
  1. All inherited RM_* variables dropped, except those explicitly named on KEEP_RM_VARS.
  2. Inherited non-RM_ live state, lock, game, and Augur variables on DROP_NON_RM_VARS dropped.
  3. Every store and lock variable in STORE_VARS pointed inside the test's own per-test scratch directory
     (<scratch_dir>/_rm_stores/...), with TMPDIR set to <scratch_dir>.
"""
import os

STORE_SUBDIR = "_rm_stores"

# The named keep list of RM_* variables preserved from the parent environment.
# Every other inherited RM_* variable (RM_ACCOUNT_ROUTE, RM_HOST_SWITCH_FILE, RM_PICKED_ACCOUNT,
# RM_CONTROL_DB, RM_CONTROL_SNAPSHOT, RM_ROLE_UNIT, RM_GAME_INSTANCE, etc.) is dropped.
KEEP_RM_VARS = frozenset((
    # Test-process and publish-door live-read guard markers
    "RM_UNDER_SELFTEST",
    "RM_DOOR_NO_LIVE_READS",
    # Runner-internal nesting, shared derived cache, and trace/hook plumbing
    "RM_SELFTEST_NESTED",
    "RM_SELFTEST_CACHE_DIR",
    "RM_SELFTEST_ARM",
    "RM_SELFTEST_TRACE",
    "RM_SELFTEST_TRACE_COVERS",
    "RM_DOOR_READS",
    "RM_DOOR_READS_ROOT",
    "RM_TEST_LIVE_SETTINGS_REPORT",
    "RM_DOOR_CACHE_TRACE",
    "RM_PUBLISH_CHECK_SLOT_HELD",
    "RM_TREECHECK_SLOT_HELD",
    # Machine-local read-only install and toolchain locators (never live stores or locks)
    "RM_STEAMAPPS",
    "RM_RIMWORLD_DATA",
    "RM_VFEF_DIR",
    "RM_DOTNET",
    "RM_NATIVE_DOTNET",
    "RM_DOTNET10",
))

# Inherited non-RM_ variables that leak live game sockets, locks, RimFlow identity/ledger paths, or Augur state.
DROP_NON_RM_VARS = frozenset((
    "GABP_SERVER_PORT",
    "GABP_TOKEN",
    "RIMFLOW_DRIVER_LOCK",
    "RIMFLOW_BRIDGE_LOCK",
    "RIMFLOW_DISPATCH_LOCK",
    "RIMFLOW_LEDGER",
    "RIMFLOW_ITEMS",
    "RIMFLOW_ROUTES",
    "RIMFLOW_SCHEDULE",
    "RIMFLOW_GITINDEX",
    "RIMFLOW_GIT_CWD",
    "RIMFLOW_SEAT",
    "RIMFLOW_BRIDGE_SEAT",
    "RIMFLOW_ITEM",
    "RIMFLOW_MODE",
    "RIMFLOW_PROBE",
    "RIMFLOW_OWNER_ACT_STAMP",
    "RIMFLOW_OWNER_CHAT_DIRS",
    "RIMFLOW_OWNER_TERMINAL",
    "RIMFLOW_PREFLIGHT_RUNS",
    "RIMFLOW_PREFLIGHT_BREAK",
    "RIMFLOW_RAN_BY",
    "RIMFLOW_LEASE_TTL",
    "RIMFLOW_TEST_NOW",
    "AUGUR_HOME",
    "AUGUR_SNAPSHOT",
    "AUGUR_LIVE_DIR",
    "AUGUR_CLAUDE_STATUS_DIR",
    "AUGUR_JOB_NAME",
))

# Store and lock variables pointed inside the per-test scratch directory (<scratch_dir>/_rm_stores/<rel>).
# Variables whose mere presence alters reader semantics (RM_CONTROL_DB skips auto-seeding,
# RM_CONTROL_SNAPSHOT forces snapshot mode, RM_HOST_SWITCH_FILE forces JSON file read,
# RM_ACCOUNT_PLAN_DIR disables the RM_UNDER_SELFTEST short-circuit in codex_advice/picture_judge,
# RM_RUN_VOIDS_FILE opts a test store into void recording) are deliberately dropped above rather than
# pre-populated here. RM_DATA_ROOT is dropped rather than pointed at Linux TMPDIR because Windows
# dotnet.exe mod tests resolve a Windows-accessible build root via rmpaths.py.
STORE_VARS = {
    "RM_DISPATCHER_STATE": "dispatcher",
    "RM_OPS_WATCH_DIR": "ops_watch",
    "RM_MATURATION_DISPATCH_DIR": "maturation_dispatch",
    "RM_LIST_DISPATCH_DIR": "list_dispatch",
    "RM_WORK_BUNDLE_DIR": "work_bundle",
    "RM_REFUSAL_DIR": "refusals",
    "RM_STOP_BLOCKS_DIR": "stop_blocks",
    "RM_CONDUCTOR_LOG": "conductor_log.md",
    "RM_TIMER_GUARD_READING": "timer_guard_reading",
    "RM_CONSULT_RECEIPTS": "consult_receipts",
    "RM_STREAMS_DIR": "streams",
    "RM_SWITCH_PLAN_DIR": "switching_plan",
    "RM_HANDOFF_JOURNAL": "handoff_journal.jsonl",
    "RM_ROUTE_JOURNAL": "route_journal.jsonl",
    "RM_SURPRISE_BOOK": "surprise_book.jsonl",
    "RM_SITE_WATCH_DIR": "site_watch",
    "RM_WRAPUP_DIR": "wrapup",
    "RM_CARDS_LOOK_STORE": "cards_look",
    "RM_TIMER_COST_DIR": "timer_cost",
    "RM_ACCOUNT_RESETS_DIR": "account_resets",
    "RIMFLOW_DRIVER_LOCK": "driver_lock.json",
    "RIMFLOW_BRIDGE_LOCK": "bridge.lock",
    "RIMFLOW_DISPATCH_LOCK": "dispatch.lock",
    "AUGUR_HOME": "augur",
    "AUGUR_CLAUDE_STATUS_DIR": "augur_claude_status",
}


def clean_base(base_env=None):
    """Copy base_env with inherited RM_* (outside KEEP_RM_VARS) and DROP_NON_RM_VARS removed."""
    src = os.environ if base_env is None else base_env
    return {
        k: v
        for k, v in src.items()
        if k not in DROP_NON_RM_VARS and (not k.startswith("RM_") or k in KEEP_RM_VARS)
    }


def clean_env(base_env=None, scratch_dir=None, *, extra=None):
    """Build the clean child environment for one selftest run.

    Drops all inherited RM_* variables outside KEEP_RM_VARS and all DROP_NON_RM_VARS.
    When scratch_dir is provided, sets TMPDIR to scratch_dir and points every variable in
    STORE_VARS inside <scratch_dir>/_rm_stores/. Extra variables are applied last.
    """
    env = clean_base(base_env)
    if scratch_dir:
        store_root = os.path.join(str(scratch_dir), STORE_SUBDIR)
        try:
            os.makedirs(store_root, exist_ok=True)
        except OSError:
            pass
        env["TMPDIR"] = str(scratch_dir)
        for key, rel in STORE_VARS.items():
            env[key] = os.path.join(store_root, rel)
    if extra:
        for key, val in extra.items():
            if val is None:
                env.pop(key, None)
            else:
                env[key] = val
    return env
