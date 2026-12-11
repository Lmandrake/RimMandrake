# Polish: tests-earn-their-place

- `src/RimMandrake/Utils/selftest_tests_earn_their_place.py`: line 303 creates `tempfile.mkdtemp()` for `--report` without removing it (wrap in `tempfile.TemporaryDirectory()`).
