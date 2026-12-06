# Polish: launch refusal waits and the deploy before a visit

One line per minor finding; nobody fixes these (standing ruling "Code is clean when its promises are tested").

- `src/RimMandrake/rimflow/selftest_launch_wait_and_deploy.py`: `Fixture.close()` and `stale_tick()` do not remove their `tempfile.mkdtemp` directories on exit.
