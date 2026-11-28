# Polish beside `design/specs/2026-11-26-deploy-index/boundary.md`

- `src/RimMandrake/Utils/selftest_deploy_index.py`: `t_a_new_time_is_a_difference` does not check that the file is read again, and same bytes with a new time is untested; `t_a_bad_index_never_fails_the_plan` has a dead `bad` variable and an unused blocker dir.
