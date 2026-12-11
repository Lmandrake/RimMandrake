A program that calls rimflow cli.py from a service must pass --seat: a systemd service sets no RIMFLOW_SEAT and cli.py refuses the filing, so the program's work silently never reaches the ledger (visit_fix_reads.py, Pyrelands visit 1: no fix read was ever queued).
item: RIMMANDRAKE_ROUTE_PYRELANDS_VISIT_ONE_FAILURES_BACK_RUN_THREE
