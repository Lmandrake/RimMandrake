# Later list: polish for the fresh read beside the fixing run

One line per claim, beside `boundary.md`.

- `src/RimMandrake/rimflow/selftest_fresh_read_beside.py:188` (`test_the_gemini_reader_runs_where_agy_is`): include `"GeminiPatchBack"` in `self._gemini_route_cases(...)` so `code_review_status.py check src/RimMandrake/rimflow/fresh_read_gemini.py` also runs the remote patch-back tests (they already run in `selftest_fresh_reader_gemini_route.py` under `pipeline_tests.d`). risk: a future `fresh_read_gemini.py` patch-back regression would not fail `selftest_fresh_read_beside.py` standalone.
