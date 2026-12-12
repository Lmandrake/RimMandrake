# Polish

- `src/RimMandrake/Utils/pipeline_tests.d/tests/selftest_range_check_acceptance.py.json`: rename to include the `Utils.` prefix that `shared_lists.row_name` produces for `src/RimMandrake/Utils/selftest_range_check_acceptance.py` (risk: `publish.pipeline_delta` and `test_budget.row_file` look up the `row_name` path, so editing the registration row alone does not select `selftest_range_check_acceptance.py`, and `shared_lists.py add-test` would write a twin row file).
