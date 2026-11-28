- new_machinery_review.py (fresh read 2026-11-28): `it['effect']` subscripts the item while _title also takes an object;
  the one call site (list_dispatch.py) passes a dict.
- new_machinery_review.py: a pipeline_tests.json without `pipeline_files` raises KeyError that main() does not catch
  (a traceback, not "Could not file").
