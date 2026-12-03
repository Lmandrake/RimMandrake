# Five Rot plants: one plant per file

Item: `RIMMANDRAKE_SPLIT_ROT_PLANT_SHEETS_ONE_PLANT_PER_CELL` (filed from `VIOLETWIMPLE_TILEGRID_FIX_CAPS_ON_PARADE`).
Made 2026-12-02 by a work bundle (BENCH). The sister folder `../violetwimple_one_plant_2026-12-02/` holds the same
decision for the pursk hood (`RM_VioletWimple`), its shape census and `cc.py`. Nothing here ships until the owner
answers.

## The fault

Each plant draws with `Graphic_Random`: the game picks one file of the plant's folder for each plant and draws it on
one cell. These files hold two or three plants side by side, so each such cell draws twins or triplets:

| plant (def) | multi-plant files (byte-equal pairs joined by =) |
|---|---|
| `RM_AgelessCap` | `AgelessCap_A` = `AgelessCap_d` (two mushrooms); `AgelessCap_e` (three small caps, set high in the cell) |
| `RM_FlakespireFungus` | `FlakespireFungus_c` (twin spires) |
| `RM_FruitingBodies` | `FruitingBodies_A` = `_e` (two small tufts, set high); `FruitingBodies_B` = `_f` (two lobes) |
| `RM_Nuitae`, `RM_NuitaeMarsh` | `Nuitae_A` = `Nuitae_f`, `Nuitae_g` (two mushrooms, each with its own puddle) |
| `RM_RegenerantVeil` | `RegenerantVeil_B` = `_e` (two veils, one above the other) |

All these files carry his keep (his sheet `therot_sheet_2026-10-05`, 2026-10-10, and the bulk accept of renders of 2026-10-18, commit 51ac4eb1cb).
To replace or retire a kept picture is one of his five acts.

## The independent judge

A fresh Opus judge that made none of this judged by `design/RimMandrake/art_judge_brief.md`:

- the multi-plant files: a flaw in 7 of 8 (B3, and D3 for the two that sit high). `FruitingBodies_B` reads acceptably
  as one mould patch. Under the brief's rule E3 a kept picture stays KEEP, with the concern recorded;
- the 17 cuts: all PASS, each one whole plant in its folder's style, base near the cell floor;
- one kept single file breaks B1a ("A heavy drawn keyline is STYLE_OFF"): `AgelessCap_B` has a black outline and purple
  gills, unlike its pearly siblings. It stands out more once the cuts come in. Path, if he wants it: a redraw without
  the outline, in the pearly style;
- polish, which blocks nothing: the `AgelessCap_e` and `FruitingBodies_A` cuts are soft from about 3x enlargement (it
  does not show at the game's closest zoom); some byte-equal pairs give one picture twice the odds.

Pictures: `overview_sheet.png` (per plant: the current single-plant files, then the cuts) and
`field_now_vs_proposed_<plant>.png` (a field at 64 and 32 px per cell, now on the left, proposed on the right). In
AgelessCap the three `e` cuts become large pearly domes; the proposed field looks visibly different from today's.

## The candidates (no repaint)

`split_n.py <source> <stem> <fraction>` cuts each file into its large connected shapes (alpha > 0; a shape of at least
15% of the largest), gives each small shape to the nearest plant, scales each plant so its long side is `fraction` of
the canvas (0.92; Nuitae 0.75, the size of its single files) and sets its base near the floor.

## The question

Recommended, per the judge, folder by folder:

- AgelessCap: add `AgelessCap_A_l`, `_A_r`, `_e_1`, `_e_2`, `_e_3`; retire `AgelessCap_A`, `_d`, `_e`; keep `_B`.
- FlakespireFungus: add `FlakespireFungus_c_l`, `_c_r`; retire `FlakespireFungus_c`.
- FruitingBodies: add `FruitingBodies_A_l`, `_A_r`; retire `FruitingBodies_A`, `_e`. For `_B` and `_f` (acceptable
  as they are), the judge prefers the cuts `FruitingBodies_B_l`, `_B_r` for scale; either way is fine.
- Nuitae: add `Nuitae_A_l`, `_A_r`, `_g_l`, `_g_r`; retire `Nuitae_A`, `_f`, `_g`.
- RegenerantVeil: add `RegenerantVeil_B_l`, `_B_r`; retire `RegenerantVeil_B`, `_e`.

Other answers: any subset, plant by plant; or keep all as they are (the item is then dropped).

On his answer, through the art ledger only, for each added file and each retired file:

```
python3 src/RimMandrake/Utils/art/art.py install TheRot RotSporeKit/Things/Plant/<Plant>/<cut>.png --file design/concepts/TheRot/art_candidates/rot_plants_one_plant_2026-12-02/<cut>.png --owner-said "<his words>"
python3 src/RimMandrake/Utils/art/art.py purge <sha of the retired file> --owner-said "<his words>" --release-keep
```

## His answer (2026-12-02, about 6:22 PM PST)

He approved item (1) of the Conductor's art card: "Approve Mynock proposed. FanbackV_C. Neebray. and all the mushrooms.
Approved." Work bundle WB-art-mod-TheRot-20261203-022607 installed every judged cut (FruitingBodies_B_l and _B_r
included, as the card showed) with `art.py install --owner-said`. It retired every multi-plant file through the art
ledger (`artledger.retire`, bytes archived in the art store, not purged), and released his keeps on them with
`art.py release`. AgelessCap_B stays as it is.
