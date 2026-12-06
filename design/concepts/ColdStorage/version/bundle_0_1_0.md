# ColdStorage 0.1.0: the kept tickets, for one worker

Written 2026-12-05 at 6:40 PM PST by the BENCH helper of item `RIMMANDRAKE_PREPARE_COLDSTORAGE_BY_HAND_SO_THAT_IT_CAN`.
Each open ledger item of ColdStorage was read against the code of `462ff6f0f2`. The pipeline readings are on
`readiness.md`.

**Nothing on this page starts before his answer on the mod's home** (`readiness.md` §Verdict). On (a), the worker of
this page is the Designer, and then the first builder. On (b), the page moves whole to the Cuisine concept. On (c),
only the art lane runs. ColdStorage has no locked bars, so no item below is a build order. Each item is an input that
the Designer must account for at stage 0 (`designer_grounding.md`: what is built is clarified, never put up for keeping).
Each item is also a check that the first test table must hold.

## For 0.1.0 (the proposed split in `admission_proposal.md`; the Designer decides)

| Item | State | Read against today's code | What the worker does |
| --- | --- | --- | --- |
| `COLDSTORAGE_DESIGN_FIRST_TOUCH` | proposed | The Designer item of `stage.json`. Its title still names "Relentless", a retired loop. Its note of 2026-11-20 says it runs through the pipeline's Designer stage. | The first Designer run (`role_launch.py run-now`) works it. Close it at the lock. |
| `COLD_STORAGE_PROOF_VERIFY_ROT_RATES_LIVE` | built at `a7c2e692ab`; owes A1 to A6 at L2 | The proof script and `Source/RM_ColdStorageProof.cs` exist (last changed in `b210f72651` and `b8fbf6361f`, November). They were never run live. Clauses A1, A5 and A6 serve 0.1.0; A2 to A4 serve later versions (`admission_proposal.md`). Its home was corrected in this pass, from `mod:TheSump` to `mod:ColdStorage`. | At the live plan: restage A1, A5 and A6 as Python scenes on the scene library, with the verdicts in Python. Take the C# probe out of the shipped DLL (`standing_rulings.md` §What Python cannot reach goes into the bridge's C#). Declare each scene's C# by parts (`readiness.md` §What one fix sends back). Close the item when the live plan's rows decide the same claims. |
| `COLD_STORAGE_DEFS_FIX_DOUBLED_CATEGORY` | built at `de8ad06e48`; owes a live load | The fix landed: the repeated `thingCategories` children are gone from ColdStorage, Cuisine and TheSump. The outcome is a clean log at load, which only the game shows. | Becomes the 0.1.0 clean-load check, a red error count in `Player.log` on the small list. Close it on that row. |
| `COLD_STORAGE_RSW_RESEARCH_VERIFY_LAYOUT` | ready, needs game-up | `RSW_CoolingUnits` (5.00, 5.60) and `RSW_CryoStorage` (16.00, 5.60) in `RSW_CoolingUnits.xml`. No other research project of this repo sits on either cell (read 2026-12-05). Whether a vanilla or DLC project shares a cell cannot be read without the game or RimSage. | A walk station: the research tab with both projects in view. One look decides it. |
| `COLD_STORAGE_LADDER_ART_JUDGE_SHEET` | proposed (art) | `art_owed_check.py cooling` and `coldstorage` read NOT MET today: stand-in textures. 13 renders of 2026-10-26 wait unjudged (`design/concepts/MachineLooks/kept_art.md`). | The art lane, on its own schedule. A hold does not stop it. |
| `COLD_STORAGE_ART_BUILD_SPRITE_BATCH` | ready (art) | `art_owed_check.py carbon` is met (2026-12-02). `motes` reads 1 of 3, and `reskin` reads 0 of 6. Its outcome check is `version/art_owed_check.py`, and its selftest reads OK. | The art lane. The 0.1.0 part is the cooling units and the crock. The rest waits with its parts. |

## For a later version (the next-version list, or the mod that owns the part)

| Item | Home | Read against today's code | Version |
| --- | --- | --- | --- |
| `STASIS_LOCKER_BUILD_ANCIENT_COMPLEX_LOOT` | ColdStorage | Built (`ed029a74a6`). `Patches/ColdStorage_AncientComplexLoot.xml` is present, and the selftest pins its rooms. | later (stasis) |
| `RAKATAN_STASIS_LOOT_BUILD_HELD_PROVISIONS` | StructureInjectionsRUT | Built (`ae47cd2cc2`). | later (stasis) |
| `STASIS_PROVISIONS_BUILD_RUT_LOOT_TOGGLE` | StructureInjectionsRUT | Not built: a setting for the loot above. | later (stasis) |
| `COLD_STORAGE_CUISINE_BUILD_PRESERVE_DISHES` | Cuisine | Built (`7417d810fa`). The selftest reads `RSW_PreservedDishes.xml`. | later (Cuisine's tastes) |
| `VCE_CANFISH_FIX_RESKIN_SKIPS_BILL` | Cuisine | Built. The selftest checks that each reskin operation is a FindMod. | later (VCE reskin) |
| The drinks chiller | ColdStorage | `version/next_version/README.md` (moved from the ledger 2026-12-01). | 0.2.0 |

## Dropped in this pass

None. No item is stale: each one's target exists in today's code, and each open need (a live read, art) is still owed.
</content>
</invoke>
