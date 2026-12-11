# Polish: tests-earn-their-place

- `src/RimMandrake/Utils/tip_check.py`: `_pass` calls `TB.record(top, root)` twice per pass (lines 1011 and 1041, measured 5.1 s per call on live Archmagi records); reuse one `rec = TB.record(top, root)` for both `landing_selection` and `fit`.
