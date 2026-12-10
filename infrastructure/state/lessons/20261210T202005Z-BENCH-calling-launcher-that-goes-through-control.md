Calling a launcher that goes through control.launch_unit (cert_rerun_unit and the like) with a fake runner from 'python3 -c' admits a real run in the LIVE control store, because test_process() is false there and db_path() is the live store. Probe launchers only from a selftest_*.py file (its own store) or with RM_CONTROL_DB set; a stray admit is closed by control.reconcile() after its launcher is gone.
item: RIMMANDRAKE_REPAIR_WRECKEDMACHINES_FORM_REFUSAL_AT_THE_RUN_THREE
home: infrastructure/state/facts/tool_traps.md
