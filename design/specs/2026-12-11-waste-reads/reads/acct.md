# Waste read 360 (light): `acct`

- Source sha256: `54827c494f8becec53b97ebebef1b2672b9b5e7b4a9002609247335b6625eda6`
- origin/main sha: `c2753db66ea37668dd000ab92fdc28aeea81a4e5`
- light pass (owner card 2026-12-16: finish at lower cost); no recurring caller: checked `.claude/settings.json` (no hook), `src/RimMandrake/Utils/systemd/*.service` and `ops_clocks.json` ExecStart lines (account-plan.service/.timer run `account_plan.py pass` directly, not the `./acct` wrapper), `./publish` (no `acct` reference), scratch/macpublish.sh; no launchd plist, cron, or loop over a store invokes `./acct`. Several selftests (`selftest_account_plan.py`, `selftest_account_plan_double_switch.py`) and many `rimflow/*.py` modules invoke `./acct` as a CLI under test or from docs/comments — not recurring callers per the ticket's own carve-out.

## Findings
- No dead code: the file is 11 lines (shebang, header comment, usage line, pointer comment, one `if sweep: exec account_plan_sweep.py` branch, default `exec account_plan.py`). Every line is either a comment or live dispatch logic; no unused import/function/param/constant exists to remove.
- Polish (not fixed): none noted; the wrapper is minimal and already does one thing.

## Tests
- Ran `python3 src/RimMandrake/Utils/selftest_account_plan.py` before touching anything (no code change made): 0 FAIL, all cases `ok`. Not re-run after, since nothing changed.

## NOT READ
- `src/RimMandrake/Utils/account_plan.py`, `src/RimMandrake/Utils/account_plan_sweep.py` (the two scripts `acct` dispatches to) — out of scope for this file's waste read.
