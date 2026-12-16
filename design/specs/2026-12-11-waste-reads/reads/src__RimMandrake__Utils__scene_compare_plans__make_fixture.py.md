# waste read 358 (light): src/RimMandrake/Utils/scene_compare_plans/make_fixture.py

- source sha256: `db1a283cedcbdd8d60856fdcf356131277bc960c5a3191830ad4f3334c15521a`
- origin/main sha at read time: `c42f590bc019374d4a487fb7f0d49ea564c2c314`
- light pass (owner card 2026-12-16: finish at lower cost)
- no recurring caller: grepped repo-wide for `make_fixture.py`/`scene_compare_plans`; no timer/service/hook/publish
  path calls it. `colony_drift.py` only names it in a docstring (the fixture it expects, not an import). No selftest
  imports it either — `selftest_scene_compare.py` has zero references to `make_fixture` or `scene_compare_plans`.
  It is a one-shot CLI tool run by hand per its own usage line.

## findings

- No dead code found: every import (`json`, `os`, `sys`), the `FIXTURE` constant, and every local
  (`pawns`, `rows`, `r`) are used. 28 lines, single function, no redundant decider.
- Polish (not fixed, behaviour-preserving-only pass): `main()`'s return value reads `r.get("success")` and `rows`
  truthiness together but prints before checking either — fine for a one-shot CLI, not a flaw worth touching here.

## tests

- None run: no code changed.

## NOT READ

- `scene.py`'s `open`/`raw` implementation (the import target) — out of scope for this file's read.

RESULT 358 DONE fixes=0
