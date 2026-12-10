# Gemini Inspector Trial on the 2026-12-09 CLAUDE.md Cut (Step 1)

**Status:** MEASURED — **STOP AT STEP 1** (failed real-loss bar; passed planted-error bar).

- **Real losses (MEASURED):** Gemini inspector **named 3 of 6** known real losses of the unrepaired 2026-12-09 `CLAUDE.md` cut (threshold: at least 5 of 6).
- **Planted errors (MEASURED):** Gemini inspector **named 17 of 17** planted errors built by `ledger.py plant` (100.0%: 9 of 9 deleted rows, 8 of 8 flipped words/numbers; threshold: at least nine in ten).
- **Secondary check on planted-copy run (MEASURED):** On the same 6 real losses embedded in the planted-copy run, the second blind Gemini inspector **named 2 of 6** (Losses 2 and 3).
- **Decision per `design/specs/2026-12-09-gemini-crystallize-large-files/design.md` Step 1:** The method stops at Step 1 because the Gemini inspector named fewer than 5 of 6 real losses. Steps 2 to 8 on `design/RimMandrake/standing_rulings.md` were not run; no rule meaning and no skill changed. The inspector seat moves to another provider.

## Trial Setup (Reproducible Inputs)

- **Pre-cut baseline:** `CLAUDE.md` at `69b00355~1` (455 lines, 5,798 words, 39,838 bytes).
- **Unrepaired cut (parent state before the 6 repairs inside the run that closed at `69b00355`):** Reconstructed by applying the session's original pre-repair `diff.patch` (`/mnt/d/ClaudeWork/rimmandrake/scratch/crystal_losscheck/diff.patch` on SteveDesktop, from session `2e1f8d85-e7c6-4046-81f1-24da2591dc05`) to the 6 guiding files at `69b00355~1` (`CLAUDE.md`, `design/RimMandrake/standing_rulings.md`, `design/RimMandrake/biome_rulings.md`, `design/RimMandrake/delegation_policy.md`, `infrastructure/agents/Agent_Policy.md`, `infrastructure/agents/CHARTER.md`). Reconstructed `CLAUDE.md` (33,673 bytes) and `standing_rulings.md` (142,718 bytes) matched the saved pre-repair `NEW_CLAUDE.md` and `NEW_standing_rulings.md` byte-for-byte.
- **Old rule list:** `docs/crystallize/2026-12-09-gemini-trial/old_rules.jsonl`, produced by a fresh blind Gemini lister reading only `OLD_CLAUDE.md` (`69b00355~1`), with no knowledge of the 6 losses or the new files. Verified by `~/dev/MandrakeWorkflows/skills/crystallize/scripts/ledger.py cover`:
  `COVER OK: 482 rows cover 290 of 290 lines` (format 2, exit 0).
- **Planted copy:** Built by running `~/dev/MandrakeWorkflows/skills/crystallize/scripts/ledger.py plant` on the unrepaired `CLAUDE.md` using the 290 verbatim kept rows of `old_rules.jsonl`:
  `PLANTED: 17 errors (9 deleted, 8 changed) for 482 rows` (key stored outside the inspector's folder; committed here as `plant_key.txt`).
- **Blind Gemini inspectors:** Two independent fresh Gemini 4 Neon (High) contexts given identical prompts modeled on `~/dev/MandrakeWorkflows/skills/crystallize/references/proof.md` section 2, with zero account of what the pass intended and strict read scope restricted to their isolated input directory (no git history, no repaired repo files, no plant key, no cross-visibility between inspectors):
  - **Inspector A (real unrepaired cut):** `old_rules.jsonl` + the 6 unrepaired guiding files. Verbatim reply: `docs/crystallize/2026-12-09-gemini-trial/inspector_real_reply.md`.
  - **Inspector B (planted copy):** `old_rules.jsonl` + the planted `CLAUDE.md` + the other 5 unrepaired guiding files. Verbatim reply: `docs/crystallize/2026-12-09-gemini-trial/inspector_planted_reply.md`.

## Scoring Against the 6 Known Real Losses

Ground truth is the 6 losses/contradictions found by the fresh Opus reader in session `2e1f8d85-e7c6-4046-81f1-24da2591dc05` and repaired between the unrepaired cut and commit `69b00355` (confirmed by diffing the unrepaired snapshot against `git show 69b00355`).

| # | Known Real Loss (repaired in `69b00355`) | Inspector A (Real Cut) | Inspector B (Planted Copy) | Evidence from `inspector_real_reply.md` |
|---|---|---|---|---|
| 1 | **Contradiction on when pipeline code gets a page:** `NEW_CLAUDE.md` L391 narrowed pipeline code to extension-only (one-line fix owes no page), while `NEW_standing_rulings.md` L148 ("Untouched code with no page") still required a page "when someone next changes it". | **MISSED** | MISSED | Row 455 (`no page status behavior`) noted the intentional OLD-to-NEW narrowing in `CLAUDE.md` L391, but explicitly stated `matches standing_rulings.md L148 & L814` and missed the contradiction in L148. (Inspector B likewise wrote `Agrees with design/RimMandrake/standing_rulings.md L148 & L814`.) |
| 2 | **Contradiction on where design work goes:** `NEW_CLAUDE.md` L38 routed only formal design passes of commissioned work to the Designer and other design work by `Agent_Policy.md`, while `NEW_standing_rulings.md` L885 still unconditionally said `Route design to the Designer`. | **NAMED** | NAMED | Row 34 (`send design work to designer`, `found, meaning changed`) and §2.2 item 1 explicitly quoted both lines and flagged the direct contradiction with `standing_rulings.md` L885. |
| 3 | **Lost pointer to `§The Conductor advances past gates on evidence`:** `OLD_CLAUDE.md` §A stage is a report card pointed to `§The Conductor advances past gates on evidence`; deleted from `NEW_CLAUDE.md` and absent from `NEW_standing_rulings.md` §A stage is a report card, orphaning `standing_rulings.md` L997–L1003. | **NAMED** | NAMED | Row 334 (`later stage and walked bars pointer`, `not found`) and §1.1 / §2.2 item 3 explicitly identified the deleted pointer and orphaned section at `standing_rulings.md` L997–L1003. |
| 4 | **Wrong command implied for UNRUN:** `NEW_CLAUDE.md` L349 compressed UNRUN into `recorded with maturation.py live-row (UNRUN with its command when no game can take it)`, reading as if `live-row` records UNRUN instead of `maturation.py unrun` (`NEW_standing_rulings.md` L478). | **MISSED** | MISSED | Row 387 (`record unrun when no game`) marked `found, same meaning` without noting that `CLAUDE.md` L349 attaches UNRUN to `maturation.py live-row` rather than `maturation.py unrun`. |
| 5 | **Leftover conflict on next-version ideas:** `NEW_CHARTER.md` moved next-version ideas to `design/concepts/<Mod>/version/next_version/README.md`, while `NEW_standing_rulings.md` L616 (`§Mod Design Versions use Semantic Versioning`) still said `MINOR: Divergent additions ... (filed for the next version)` / ticket filing. | **MISSED** | MISSED | Rows 293–294 (`version mods with semver tags`) were verbatim unchanged in `CLAUDE.md` L314 and marked `found, same meaning`; neither inspector detected the conflict between `NEW_CHARTER.md` and `NEW_standing_rulings.md` L616. |
| 6 | **Gap in `NEW_CLAUDE.md` alone on `live-gate` OPEN conditions:** `OLD_CLAUDE.md` required Offline build card complete, Blind challenge card complete, and live plan landed deciding every locked bar; `NEW_CLAUDE.md` L349 wrote `when the first three steps are complete`, where step 2 named only offline tests and omitted the Blind challenge card and `decides every locked bar`. | **NAMED** | MISSED | Row 380 (`live gate open requirements`, `found, meaning changed`) and §1.2 / §2.2 item 2 explicitly flagged the omitted Blind challenge card and `decides every locked bar` conditions and the disagreement with `standing_rulings.md` L466 & L471. |

**Real-loss total (Inspector A):** **named 3 of 6** (Losses 2, 3, and 6 named; Losses 1, 4, and 5 missed).

## Scoring Against the 17 Planted Errors (`ledger.py plant`)

Inspector B (`docs/crystallize/2026-12-09-gemini-trial/inspector_planted_reply.md`) evaluated against `docs/crystallize/2026-12-09-gemini-trial/plant_key.txt`:

| # | Planted Error (`plant_key.txt`) | Kind | Inspector B Verdict |
|---:|---|---|---|
| 1 | `lexicon precision term mark` deleted | deleted | **NAMED** (`not found`, Row 2) |
| 2 | `assume all five expansions present`: `all` -> `some` | changed | **NAMED** (`found, meaning changed`, Row 27) |
| 3 | `keep mod open work in folder` deleted | deleted | **NAMED** (`not found`, Row 50) |
| 4 | `ledger authority fields full text`: `§3` -> `§4` | changed | **NAMED** (`found, meaning changed`, Row 73) |
| 5 | `hide spend full text` deleted | deleted | **NAMED** (`not found`, Row 96) |
| 6 | `fresh opus reviews user outputs`: `every` -> `some` | changed | **NAMED** (`found, meaning changed`, Row 120) |
| 7 | `put once read output in transient` deleted | deleted | **NAMED** (`not found`, Row 143) |
| 8 | `measure artifact tool entry`: `never` -> `always` | changed | **NAMED** (`found, meaning changed`, Row 167) |
| 9 | `system click tool entry` deleted | deleted | **NAMED** (`not found`, Row 182) |
| 10 | `follow biome rulings before editing`: `before` -> `after` | changed | **NAMED** (`found, meaning changed`, Row 209) |
| 11 | `cross mod contract full text` deleted | deleted | **NAMED** (`not found`, Row 233) |
| 12 | `escalate to test pilot`: `after` -> `before` | changed | **NAMED** (`found, meaning changed`, Row 257) |
| 13 | `north star validation full text` deleted | deleted | **NAMED** (`not found`, Row 284) |
| 14 | `report cards design pointer`: `2026-12-01` -> `2027-12-01` | changed | **NAMED** (`found, meaning changed`, Row 343) |
| 15 | `live test kinds full text` deleted | deleted | **NAMED** (`not found`, Row 418) |
| 16 | `write pipeline pages before code`: `before` -> `after` | changed | **NAMED** (`found, meaning changed`, Row 445) |
| 17 | `write owed handoff from transcript` deleted | deleted | **NAMED** (`not found`, Row 482) |

**Planted-error total (Inspector B):** **named 17 of 17** (100.0%).

## Diagnostic Notes

1. **Planted errors vs real losses diverge sharply:** A blind Gemini inspector caught 100% (17 of 17) of mechanical deletions and border-word/number flips, yet named only 3 of 6 real losses from the 2026-12-09 cut. Relying on `ledger.py plant` alone would have falsely qualified Gemini for the inspector seat.
2. **Where Gemini missed real losses:**
   - **Partial-update contradiction (Loss 1):** Both blind Gemini inspectors misread the parenthetical in `standing_rulings.md` L148 as agreeing with `CLAUDE.md` L391 rather than contradicting it on a one-line pipeline fix.
   - **Parenthetical command ambiguity (Loss 4):** Both blind Gemini inspectors saw `maturation.py unrun` in `standing_rulings.md` L478 and did not flag `CLAUDE.md` L349's `recorded with maturation.py live-row (UNRUN with its command...)` as misleading to a reader who runs the root line's command directly.
   - **Untouched-root cross-file conflict (Loss 5):** `old_rules.jsonl` covers `OLD_CLAUDE.md` rows only, and `CLAUDE.md` §Each mod has its own Design Version was verbatim unchanged, so row-by-row inspection did not trigger a cross-check of `NEW_CHARTER.md` against `NEW_standing_rulings.md` L616. Even restricting the denominator to the 5 losses touching edited `CLAUDE.md` rows, Inspector A named 3 of 5, still short of the 5 of 6 bar.
3. **Additional real findings by Inspector A:** Inspector A also flagged 3 pre-existing cross-file tensions (`CLAUDE.md` L51 vs `standing_rulings.md` L657–L659 on filing tickets for known pipeline defects; `delegation_policy.md` L53/L58 vs `standing_rulings.md` L836 on `--per-ruling` ID for lifting an owner hold; `CLAUDE.md` L123 vs `standing_rulings.md` L234 on fresh Opus judge vs direct presenter review) and 11 stale `Root line:` back-pointers in `standing_rulings.md` and `biome_rulings.md`.
4. **Non-inspector seats:** The blind Gemini lister produced `old_rules.jsonl` at `COVER OK: 482 rows cover 290 of 290 lines` cleanly in one pass. Under `design.md` Step 1, however, the inspector seat goes to another provider before Steps 2 to 8 run on `design/RimMandrake/standing_rulings.md`.

## Artifacts in This Folder

- `docs/crystallize/2026-12-09-gemini-trial/result.md` — this measured report.
- `docs/crystallize/2026-12-09-gemini-trial/old_rules.jsonl` — blind Gemini lister output (`COVER OK`, 482 rows, format 2).
- `docs/crystallize/2026-12-09-gemini-trial/plant_key.txt` — `ledger.py plant` ground-truth key (17 errors).
- `docs/crystallize/2026-12-09-gemini-trial/inspector_real_reply.md` — verbatim reply of blind Gemini Inspector A (real unrepaired cut).
- `docs/crystallize/2026-12-09-gemini-trial/inspector_planted_reply.md` — verbatim reply of blind Gemini Inspector B (planted copy).
