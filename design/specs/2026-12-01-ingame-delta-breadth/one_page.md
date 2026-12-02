# How broad are the in-game reruns?

The plan (MEASURED) for Gimme Some Slack 0.3.0 schedules 225 of 226 checks. This page asks how much of that plan
comes from the change and how much comes from the size of each check's declared inputs.
[Source plan](../2026-12-01-slender-pipeline/ingame-delta/proof.md)

## 1. Census of test-table declarations

MEASURED at `9d987987914`. I parsed every current `design/concepts/<Mod>/version/test_table.json`,
selected the live Stage 6 rows as `maturation.ingame_tests` does, and joined `exercises.json` by check ID.
The paused raids outside those counts are MEASURED 1 for FlowWorks and 5 for Graffiti. The declaration columns
overlap. A Python entry is a `.py` file with a named entry. Defs include declared Defs and Patches folders.
“None” is an explicit declaration of no C# exercise. MEASURED 0 eligible rows have an empty relation declaration.

| Mod | Checks | Whole C# file | Named C# parts | Followed C# parts (`::~`) | C# folder | Defs or patches | Python entry / file only | Whole mod | Explicit none |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| GimmeSomeSlack | 226 | 214 | 0 | 0 | 0 | 3 | 226 / 0 | 2 | 0 |
| FlowWorks | 62 | 39 | 0 | 0 | 13 | 2 | 57 / 5 | 0 | 0 |
| Pyrelands | 42 | 38 | 20 | 35 | 5 | 1 | 41 / 1 | 1 | 1 |
| ExplosiveKnockback | 65 | 65 | 0 | 0 | 0 | 1 | 11 / 0 | 0 | 0 |
| Graffiti | 27 | 2 | 0 | 0 | 0 | 0 | 27 / 0 | 0 | 0 |
| LeaningScrub | 79 | 0 | 0 | 0 | 0 | 0 | 79 / 0 | 0 | 0 |
| WreckedMachines | 27 | 0 | 0 | 0 | 0 | 0 | 27 / 0 | 27 | 0 |

MEASURED spread of distinct C# paths written per check. Each pair gives files × checks.
Folder expansion counts tracked C# files. Whole-mod scope is counted separately.

| Mod | Explicit C# paths × checks | Range with C# folders expanded |
| --- | --- | ---: |
| GimmeSomeSlack | 0×12, 1×2, 2×7, 3×1, 4×3, 7×2, 14×37, 15×4, 16×4, 17×3, 18×2, 21×3, 22×6, 23×7, 24×4, 30×1, 34×55, 36×24, 37×8, 38×5, 39×1, 40×1, 42×5, 46×2, 47×3, 48×1, 50×2, 51×4, 54×8, 56×3, 57×1, 59×1, 61×1, 64×1, 125×1, 127×1 | 0–127 |
| FlowWorks | 0×23, 1×9, 2×4, 3×4, 15×1, 18×1, 19×1, 21×1, 24×2, 25×1, 26×1, 27×1, 28×1, 29×1, 31×2, 32×2, 35×1, 36×1, 42×1, 44×2, 45×1, 53×1 | 0–553 |
| Pyrelands | 0×3, 1×2, 2×2, 3×1, 7×4, 8×10, 9×7, 10×2, 11×1, 12×4, 13×2, 14×3, 17×1 | 0–61 |
| ExplosiveKnockback | 1×6, 2×4, 3×55 | 1–3 |
| Graffiti | 0×25, 1×2 | 0–1 |
| LeaningScrub | 0×79 | 0–0 |
| WreckedMachines | 0×27 | 0–0 |

[Per-file declaration counts and majority file names](csharp_file_counts.tsv) give direct, folder and whole-mod
counts, including zeros for the mod's other tracked C# files. The last column names files in scope for more than
half of a mod's checks at whole-file granularity. A change to a mapped member can reach fewer Pyrelands checks.

- MEASURED Slack has 35 majority files including whole-mod rows. The most-declared file,
  `Aerial/ConduitStyles.cs`, covers 143 checks with those rows. ExplosiveKnockback has 3 majority files.
  `RM_MapComponent_Knockback.cs` covers 63, and `RM_KnockbackMath.cs` and `RM_KnockbackProof.cs` cover 56 each.
- MEASURED Pyrelands has 6 majority files at file granularity. WreckedMachines has 16, each covered by all 27
  whole-mod rows. FlowWorks, Graffiti and LeaningScrub have 0 majority files by declaration alone.
- Any shipped C# change also sends back checks with no declared shipped C# and no explicit opt-out. Those checks
  alone form a majority in Graffiti (MEASURED 25 of 27 for each of its 38 shipped C# paths) and LeaningScrub
  (MEASURED 79 of 79 for each of its 42 shipped C# paths). The TSV lists the paths and counts for this fallback.
  FlowWorks also has this fallback. See part 4 for the combined effect.

## 2. What the Slack change reaches

Compare the target build with the build behind each prior result. Read planted faults, scene scripts, and
bridge calls for evidence of reach.

## 3. Ways to narrow the plan

Price each way to get a finer relation and account for missed regressions.

## 4. FlowWorks 0.2.0

Count the checks that would rerun if its most-declared C# files changed.

## Rule text owed

An unreadable relation keeps its own check due. Use this page to assess the existing in-game stop.
