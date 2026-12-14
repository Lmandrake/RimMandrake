# Bridge scan merge: changes from v2 to v3 (2026-12-13)

## The new tip

- The hold check moved from `1b6f041a7d` to the current origin/main tip, `2f6fbda88c` (13:25 PST), fetched today. The tip is 304 commits further on.
- Of the 236 cited files, none changed between the two tips, and none of the 45 extra files the split cites changed either.
- The `check_origin` verdicts over the 503 unit findings are identical to v2's: 484 hold, 11 changed, 8 could not be checked.
- **Hold rate over merged Problems:** 197/199 in v3, against 103/105 in v2. The same 2 Problems are gone (fixed).

## The checker's newest rules

The skill's newest checker rejects v2's fields. Linted with today's copy, v2 shows 51 violations:

- 40 `unknown-key` violations, for `subclass` and `measure_where`;
- 11 `sites-span-code-paths` violations.

v3 renames the two fields to `x_subclass` and `x_measure_where`. Every false success now carries `reason: false-success`. v3 lints PASS: 508 findings, 0 violations.

## Ruling 1: a description mismatch is always a Problem

- 27 polish or pedantic lines were reclassed: 26 verified and 1 unverified (`read-only-raid-preview-advances-verse-rand`, measured on Archmagi).
- 7 v2 Problems were re-tagged `description-mismatch`.
- 6 new findings come from the contract-diff leads.
  - 34 leads were read one by one: 11 were kept and 23 were false positives (68 %).
  - `description_param` kept 3 of its 25 leads. `described_not_returned` kept 8 of its 9.
- 13 borderline lines were kept below Problem (`DM_BORDERLINE`).
- 11 header and comment lines were excluded (`DM_EXCLUDED_HEADERS`).

## Ruling 2: one cause is one code path

12 one-cause families became 73 causes under family headings: 70 Problems and 3 polish. In v2 they were 12 findings, 11 of them Problems.

- **The exit-code family** became 30 causes:
  - 3 shared helpers: `prove_scene_tick_wiring.connect`, `prove_three_tools.connect` and `deepfire_log_check._blind`;
  - 9 independent string-exit copies;
  - 9 own-logic paths;
  - 9 traceback exits.

  The 9 traceback exits are classed as description mismatch, because the worker books a traceback as UNMEASURED. The owner should confirm this.
- **The worker's `proof_verdict`** is named as the shared mapping. It is not a cause.
- **The cancellationToken family stays one cause**, flagged `exception`, to be confirmed. Split by file it would be 95 causes, and split by unit line 16.
- **`READ_ONLY_TOOLS` stays one cause** (`one_path`). The docstring's SAFE list becomes a separate description-mismatch cause.

## Ruling 3: caller error is a Problem

- 1 reclass: `set-roof-batch-unnamed-op-removes-roof`.
- 1 new finding: `battery-set-omitted-value-empties-battery`, the owner's example, verified at the tip.
- 5 candidates were kept polish (`CE_BORDERLINE`).
- The ruling's premise is narrower at the tip than stated. Since 2026-11-15, the companion's own tools refuse misnamed keys (`OwnStrict`), so both caller-error Problems rest on an omitted parameter.

## Ruling 4: brief-dependent findings

The rules that a reviewer of the bundled files alone would not have seen are listed in the report and in `BRIEF_DEPENDENT`. No finding changed.

## Totals

| | verified behaviour | false success | description mismatch | caller error | dead code | unverified | Problems | polish | pedantic |
|---|---|---|---|---|---|---|---|---|---|
| v2 | 51 | 9 | (in behaviour) | — | 19 | 26 | 105 | 241 | 70 |
| v3 | 68 | 28 | 49 | 2 | 19 | 33 | 199 | 217 | 68 |

## Samples and cost

- **New precision sample:** 8 Problems, all confirmed. They include 2 caller-error, 3 description-mismatch (1 of them from a contract lead) and 2 split causes, plus the 2 rated least likely.
- **Cumulative precision:** 39 of 39.
- **Cost per verified Problem:** 49,141 tokens including dead code (166), against 103,259 in v2. Excluding dead code: 55,493 (147), against 135,958. The drop is a counting effect of the rulings. These are raw unit tokens, unweighted.

## Top 20 and open measurements

- **The top 20 is now a list of causes, one per code path.** New in it:
  - the 2 exit-one helper heads;
  - 5 former false-success family heads, now their own causes;
  - `connect-cells-unknown-stuff-becomes-default`.
- **`OPEN_MEASUREMENTS.md` was rewritten.** It lists 33 open Problems: SDK 1, Archmagi 10, live game 22. v2's copy is at `merge/v2/OPEN_MEASUREMENTS_v2.md`.

## Unchanged

`merge/merge.py`, `merge/v2/merge_v2.py`, `check_origin.py`, RimMandrake and the skill. The lint ran on a scratch copy of the skill's checker. The v1 and v2 files are left in place.
