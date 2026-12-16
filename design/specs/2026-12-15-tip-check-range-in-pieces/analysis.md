# Can the tip check verify a range in pieces?

Item: `RIMMANDRAKE_READ_WITH_EVIDENCE_WHETHER_THE_TIP_CHECK_CAN`.
Question: whether `src/RimMandrake/Utils/tip_check.py` can verify a range in pieces so one red commit does not hold later fixes an hour or more behind the last-verified pointer (`verified_pointer.py`, seen 2026-12-11: `ec019320462c` waited behind `747db742635a`).
Measured on Archmagi (`origin/main` at `e844d1458d`, 2026-12-15 19:50–20:22 PST) from `rm-tip-check.service` (`journalctl --user`, `2026-12-10 00:00 PST` through `2026-12-15 19:50 PST`), `/home/mandrake/rm/tip-check/record.jsonl`, `/home/mandrake/rm/tip-check/ejections.jsonl`, and `infrastructure/state/ledger/events/RUNNER.jsonl`.

## Verdict: NO — do not verify ranges in pieces

Verifying `pointer..tip` in pieces does not solve the one-hour hold fault under any of the three concrete piece models:

1. **Chronological prefix pieces (`pointer..c1`, `c1..c2`, …)** structurally cannot advance a later fix (`ec019320462c`) past an earlier breaking commit (`747db742635a`); `tip_check._fallback` already advances to `break~1`. Splitting a 20-code-commit window into smaller ranges multiplies check work by **1.65x to 6.21x**. Under `EVER RED OR CHEAP`, one pipeline-code commit already selects a median of **52 checks (414 check-s)**.
2. **Per-file verified overlays (taking a later commit's files from `HEAD` onto `pointer`)** fail on the ticket's own incident: both production files of `ec019320462c` (`maturation.py`, `maturation_dispatch.py`) contain `import role_models as RM` added by `747db742635a`, while `src/RimMandrake/rimflow/role_models.py` does not exist at pointer `55c637c1e37b`. Overlaying them breaks imports (`ModuleNotFoundError`) and is refused by `verified_pointer.Overlay.check_or_refuse`, and violates the single-commit runner invariant relied on by `verified_pointer.running_code_ref`, `RULES_OF`, `pointer_pull.py`, `deadman_check.deployed_fix`, and `ops_watch.code_holds`.
3. **Out-of-order 3-way cherry-pick pieces (`{pointer + F}` tested as synthetic trees skipping `B`)** fail syntactically on more than half of held code commits: across **49 distinct held-range snapshots** (`716` pipeline-code commits after the earliest break), **406 / 716 (56.7%)** conflict on solo 3-way cherry-pick onto `pointer` (`tip_eject._apply_onto`), and **218 / 716 (30.4%)** still conflict under cumulative cherry-picking. Each clean piece still costs a median of **52–61 checks** to test a synthetic tree that never existed on `origin/main`. That synthetic tree also breaks single-SHA pointer consumers. Where skipping `B` is clean, linear ejection (`tip_eject.py`) already keeps holds under an hour (**median 25.8 min, max 49.9 min, 0 holds >= 60 min** across 5 ejected-only episodes).

The hold fault itself **still stands** (`30` red holds in 6 days, `13 >= 60 min`, `228–621 min/day` vs Design 0.2.0's `120 min/day` bar), and the evidence points to **two different root causes** rather than unchunked verification:

- **Cause 1 — Single-commit ejection fails 94.2% of the time on `revert_conflict` (`146 / 155` `not ejected:` events vs `9` landed revert commits)**: **19 of 50 (38.0%)** distinct fallback breaks had an overlapping commit land within **5 seconds** (same multi-commit publish, as with `747db742635a` + `aa4c1873c3`).
- **Cause 2 — `_fallback` churns on dead historical commits without re-fetching `origin/main` after fixes have already landed**: on 2026-12-11, **39.5 minutes (45.3%)** of `ec019320462c`'s **87.1-minute** wait was spent inside `_fallback` testing two old commits (`7998e37408e6` and `0b9fd5436e0b`) and moving the pointer **0 commits** — starting **72 seconds after both fixes (`2b5036f8fb` and `d02080fb73`) were already on `origin/main`**. Across 6 days, `_fallback` spent **263.0 min** across `53` runs (`108.5 min` in `34` runs that moved 0 commits), and in all `23` fallback runs `>= 60 s`, `2–108` newer commits (median `31`) were already on `origin/main` when `_fallback` began.

---

## 1. Exact anatomy of the 2026-12-11 incident (`ec019320462c` behind `747db742635a`)

All times are PST (`-08:00`), read from `git log --format=%ci` (committer time = landing time on `origin/main`) and `journalctl --user -u rm-tip-check.service`.

| time (PST) | event | detail |
|---|---|---|
| `18:59:49` | `55c637c1e37b` lands | last-verified pointer before the hold |
| `20:08:45` | `747db742635a` + `aa4c1873c3` land at the same second | both for `RIMMANDRAKE_HOLD_EVERY_ROLE_MODEL_AND_EFFORT_IN_STORE`; `747db742635a` (40 files) breaks `selftest_store_keys_have_readers.py` and `selftest_gemini_lane.py`; `aa4c1873c3` immediately edits `role_models.py` and `selftest_role_models_from_store.py`, so single-commit `tip_eject.build` fails to apply on both `a19d33c09796` and `689aa7e3dab4` |
| `20:27:49` | `ec019320462c` lands | Pyrelands unfinished-visit fix (`maturation.py`, `maturation_dispatch.py`, `selftest_maturation_dispatch.py`); prior tip-check run on `a19d33c09796` is in flight (`20:12:00–20:35:16`) |
| `20:37:54` | tip check starts on `689aa7e3dab4` | range `55c637c1e37b..689aa7e3dab4` includes `ec019320462c`; `420` checks selected (`405` run after `14` carried) |
| `20:47:42` | `2b5036f8fb` lands | Conductor fixes `selftest_store_keys_have_readers.py` (**19.9 min** after `ec019320462c`) |
| `20:58:19` | `d02080fb73` lands | Operations fixes `selftest_gemini_lane.py` (**30.5 min** after `ec019320462c`); **both reds are now fixed on `origin/main`** |
| `20:59:31` | `689aa7e3dab4` pass finishes settlement | confirms both reds, fails to eject `747db742635a` (`revert_conflict`), notes tickets, plans `_fallback` to `7998e37408e6` (`747db742635a~1`) without re-fetching `origin/main` (`49` newer commits already on `origin/main`) |
| `20:59:33–21:39:00` | `_fallback` runs **39.5 min** | verifies `7998e37408e6` (`450` checks, `21.5 min`), hits older already-fixed break `20f83cdd3ed8`, steps back to `0b9fd5436e0b` (`430` checks, `17.8 min`), hits `295d63744ba4` (already fixed by `6d3027d818` at `20:26:36` and first commit after `55c637c1e37b`), moves pointer **0 commits** |
| `21:41:39–21:54:53` | green pass on `b85e76511bdb` (**13.2 min**) | `_read_fix_first` clears the pin, `394` checks run green in `794 s`, pointer moves to `b85e76511bdb` |

Decomposition of `ec019320462c`'s **87.1-minute** wait (`20:27:49` to `21:54:53 PST`):

- `10.1 min`: waiting for prior run `a19d33c09796` to end and `689aa7e3dab4` to start (`20:27:49–20:37:54`).
- `21.6 min`: `689aa7e3dab4` pass + settlement (`20:37:54–20:59:31`), during which both fixes landed.
- `39.5 min` (**45.3%**): `_fallback` running on two dead historical commits after both fixes were already on `origin/main` (`20:59:31–21:39:00`), moving 0 commits.
- `2.6 min`: timer gap + verifier lock wait (`21:39:00–21:41:39`).
- `13.2 min`: green pass on `b85e76511bdb` moving the pointer (`21:41:39–21:54:53`).

---

## 2. Six-day live baseline (2026-12-10 00:00 PST to 2026-12-15 19:50 PST)

Source: `1,018` completed post-ejection summary runs in `journalctl --user -u rm-tip-check.service` (`918` entries in `/home/mandrake/rm/tip-check/record.jsonl`, `9` revert commits / `11` check rows in `/home/mandrake/rm/tip-check/ejections.jsonl`, `155` `not ejected:` events in `infrastructure/state/ledger/events/RUNNER.jsonl`).

### Run durations (after `EVER RED OR CHEAP`, `120a5d21b8`, 2026-12-11 08:40 PST to present)

| run class | runs | median | p90 | max | total wall |
|---|---:|---:|---:|---:|---:|
| all active (`selected > 0`) | `650` | `310 s` (`5.2 m`) | `817 s` (`13.6 m`) | `3,666 s` (`61.1 m`) | `76.63 h` |
| green pointer `MOVED` | `570` | `288 s` (`4.8 m`) | `662 s` (`11.0 m`) | `1,541 s` (`25.7 m`) | `53.56 h` |
| runs with `new_reds > 0` | `80` | `842 s` (`14.0 m`) | `2,096 s` (`34.9 m`) | `3,666 s` (`61.1 m`) | `23.07 h` |

Green passes are already short (`4.8 min` median, `11.0 min` p90, median `65` selected checks). Multi-hour lag comes from non-ejected red holds and fallback churn, not from green pass length.

### Red hold episodes (all 6 days, 2026-12-10 to 2026-12-15)

| metric | value |
|---|---|
| total red hold episodes | `30` (`24` lasted `>= 30 min`, `13` lasted `>= 60 min`) |
| hold duration (all 30) | median `52.9 min`, max `442.0 min`, total `43.41 h` |
| episodes where all reds were ejected (`5` of `30`) | median `25.8 min`, max `49.9 min` (**0 holds `>= 60 min`**) |
| episodes with `>= 1` non-ejected red (`25` of `30`) | median `60.2 min`, max `442.0 min` (**13 holds `>= 60 min`**) |
| minutes held per day (PST, 12-10 to 12-15 partial) | `620.9`, `511.7`, `288.9`, `421.4`, `533.6`, `228.1` (Design 0.2.0 bar: `<= 120 min/day`) |

### Why ejection failed (`155` `not ejected:` events in `RUNNER.jsonl` vs `9` landed revert commits)

| `not ejected` class | count | share | notes |
|---|---:|---:|---|
| `revert_conflict` (`the revert does not apply cleanly`) | `146` | `94.2%` | `85` unique `(pointer_base, fix_ticket)` pairs; `101` include `>= 1` pipeline code file (`is_code`), `43` only non-pipeline-code files (`infrastructure/agents/CONDUCTOR.md` `20x`, `design/*`, `CLAUDE.md`, mod files), `2` truncated |
| `no_single_break` | `6` | `3.9%` | suspect search found no single red commit |
| `reverted_tree_red` | `3` | `1.9%` | reverted tree failed checks |

Among the `50` distinct breaking commits named in fallback plans (`tip_check: the break of …`):
- **19 / 50 (38.0%)** had an overlapping commit land within **5 seconds** (same multi-commit publish, e.g., `747db742635a` + `aa4c1873c3`).
- **6 / 50 (12.0%)** had an overlapping follow-up commit naming the same ticket ID.

---

## 3. Evaluation of the three "in pieces" models

### Model A: Chronological prefix pieces (`pointer..c1`, `c1..c2`, …)

1. **Cannot bypass a red commit:** Any prefix of `pointer..tip` stops at `break~1`. Later commits such as `ec019320462c` sit after `747db742635a` and remain behind the pointer until the red is fixed or ejected. `tip_check._fallback` already implements moving the pointer to `break~1`.
2. **Severe selection amplification:** Measured over the `60` most recent pipeline-code (`verified_pointer.is_code`) commits on `origin/main` under `test_budget.landing_selection` (`EVER RED OR CHEAP`, live Archmagi read records and timing medians):
   - Single pipeline-code commit selection: **median `52` checks** (mean `103.5`, p90 `352`, max `407`), **median `414` check-s** (mean `660 s`).
   - Splitting three `20`-code-commit windows into smaller chronological chunks multiplies total check work because rimflow tests share wide read records (`door_inputs`) and core imports:

| piece size (code commits) | pieces per 20-commit window | check-runs multiplier | check-seconds multiplier |
|---:|---:|---:|---:|
| `1` | `20` | `x4.69` | `x6.21` |
| `2` | `10` | `x3.65` | `x4.79` |
| `5` | `4` | `x2.45` | `x2.90` |
| `10` | `2` | `x1.48` | `x1.65` |
| `20` (whole range) | `1` | `x1.00` | `x1.00` |

### Model B: Per-file verified overlay (promoting a later commit's files onto `pointer`)

Tested directly on the ticket's incident (`ec019320462c` onto pointer `55c637c1e37b`):

- `ec019320462c` modifies `src/RimMandrake/rimflow/maturation.py`, `src/RimMandrake/rimflow/maturation_dispatch.py`, and `src/RimMandrake/rimflow/selftest_maturation_dispatch.py`.
- `747db742635a` modified **both** `maturation.py` and `maturation_dispatch.py`, adding `import role_models as RM` and creating `src/RimMandrake/rimflow/role_models.py`.
- `git cat-file -e 55c637c1e37b:src/RimMandrake/rimflow/role_models.py` exits non-zero (`role_models.py` is absent at `55c637c1e37b`).
- Taking `ec019320462c`'s files directly onto `55c637c1e37b` breaks imports immediately and is refused by `verified_pointer.Overlay.check_or_refuse`.
- Allowing mixed-commit files in runner clones also breaks the single-commit invariant assumed by `verified_pointer.running_code_ref`, `RULES_OF`, `pointer_pull.py`, `deadman_check.deployed_fix`, and `ops_watch.code_holds` (mixed trees previously caused 60–75 min dispatch outages on 2026-12-05, 12-08, and 12-09, recorded in `design/specs/2026-12-04-test-time-budgets/boundary.md`).

### Model C: Out-of-order 3-way cherry-pick pieces (`{pointer + F}` tested as synthetic trees)

Measured with `tip_eject._apply_onto` across **49 distinct held-range snapshots** from `2026-12-10` to `2026-12-15` containing **716 pipeline-code commits** after the earliest break:

| measure | result |
|---|---|
| code commits after break touching break's own code files | `125 / 716` (`17.5%`) |
| solo 3-way cherry-pick onto `pointer` (`_apply_onto`) | `310 / 716` clean (`43.3%`), **`406 / 716` conflict (`56.7%`)** |
| cumulative 3-way cherry-pick chain onto `pointer` | `498 / 716` clean (`69.6%`), **`218 / 716` conflict (`30.4%`)** |
| Dec 11 incident (`55c637c1..689aa7e3`, `19` code commits after `747db742635a`) | `4 / 19` overlap break files; `11 / 19` clean solo (`8 / 19` conflict); `12 / 19` clean cumulative (`7 / 19` conflict); median `61` checks per commit |

Although `ec019320462c` itself applies cleanly onto `55c637c1e37b` (`_apply_onto` produced synthetic commit `a582e9fbc2d3`) because its hunks are in different lines of `maturation.py` and `maturation_dispatch.py`:

- Over half (`56.7%`) of held commits cannot even be solo-cherry-picked onto `pointer`, and `30.4%` fail even a cumulative chain.
- Verifying each clean synthetic tree `{pointer + piece}` still requires running a median of `52–61` checks (`~414` check-s) per piece, multiplying total verifier work while leaving `origin/main` red.
- A synthetic tree `{pointer + F}` is **not a commit on `origin/main`**: it cannot be represented by `pointer.json` (`sha`), synced by `pointer_pull.py` to SteveDesktop, or compared with `git merge-base --is-ancestor` by `running_code_ref`, `deadman_check.deployed_fix`, and `ops_watch.code_holds`.
- Where removing `B` is clean, `tip_eject.py` already constructs `{HEAD - B}` as a real commit on `origin/main`. Linear ejection keeps the single-SHA pointer invariant and keeps holds under 50 minutes (`median 25.8 min`).

---

## 4. Fallback waste measured across 6 days

| metric | value |
|---|---|
| runs that planned `_fallback` | `53` |
| total wall time spent inside `_fallback` | `263.0 min` |
| fallback runs that moved pointer `0` commits | `34 / 53` (`108.5 min` wall time) |
| fallback runs that moved pointer `>= 1` commit | `19 / 53` (`154.5 min` wall time) |
| fallback runs lasting `>= 60 s` | `23` runs (`259.5 min` total) |
| commits already landed on `origin/main` when those `23` fallbacks started | `2` to `108` commits (**median `31`**; Dec 11 `689aa7e3`: `49` commits already on `origin/main` including both fixes `2b5036f8fb` and `d02080fb73`, plus `76` more landed during its `39.5 min` run) |

---

## 5. Evidence-backed alternatives (for Conductor decision; no code changed here)

Instead of verifying ranges in pieces, the measurements point to three targeted improvements that preserve the single-SHA verified pointer:

1. **Re-fetch and check landed fixes before `_fallback` (and before stepping `_fallback` back):** When a pass finishes red, fetch `origin/main` and run `_read_fix_first` on the newest tip before spending `10–40 min` verifying dead historical commits. On 2026-12-11 this would have cut `ec019320462c`'s wait from `87.1 min` by `39.5 min` (to `~47.6 min`).
2. **Eject a breaking multi-commit landing as one unit:** When `tip_eject.build` fails on `revert_conflict` because a later commit from the same multi-commit publish (within seconds / same ticket) edited the breaking commit's files, reverting the breaking commit together with its dependent follow-up commits from that landing directly addresses `19 / 50` (`38.0%`) of fallback breaks (including `747db742635a` + `aa4c1873c3`).
3. **Narrow check selection breadth:** Reducing the `52`-check (`414` check-s) median selection per single code commit (already flagged in `design/specs/2026-12-15-tip-check-on-stevedesktop/trial.md` §Re-runs) shortens every green pass, ejection verification, and recovery run without multiplying runs.
