# Pursk hood (`RM_VioletWimple`): one plant per file

Item: `VIOLETWIMPLE_TILEGRID_FIX_CAPS_ON_PARADE`. Made 2026-12-02 by a work bundle (BENCH). This folder holds the
candidates and the evidence for one decision of the owner. Nothing here ships until he answers.

## The fault

`RM_VioletWimple` draws with `Graphic_Random` over the three files in
`src/RimMandrake/TheRot/Textures/RotSporeKit/Things/Plant/VioletWimple/`. The game picks one file for each plant and
draws it on one cell. Each file must therefore show one plant. None of the three files does:

- `VioletWimple_A.png` is a 4x2 grid of eight small glossy caps, in a flat cartoon style. One plant in three on a Rot
  map draws as a neat grid of eight specks.
- `VioletWimple_p3a.png` and `VioletWimple_p3b.png` each hold two separate painted clumps side by side, so each such
  cell draws twin clumps.

See `before_after.png` (top: the three files now; bottom: the proposal) and `judge_field_64_before.png` and
`judge_field_64_after.png` (a field of plants at 64 px per cell, now and proposed).

## Why this waits for the owner

All three files carry his keep: his sheet `therot_sheet_2026-10-05`, 2026-10-10, words "improve description, make two
other improved variants that are more realistic" (art ledger rulings `72a1ec546e7074890602` on `VioletWimple_A.png`,
sha `e972e8af…`; `b12a1532a3ec4754525d` and `b4e7ce41446d2e5deca1` on the v3a and v3b sources of the p3 files). To
replace or retire a kept picture is one of his five acts.

## The independent judge

A fresh Opus judge that made none of this art judged by `design/RimMandrake/art_judge_brief.md`:

- the three current files: all REFUSED, because each file holds more than one plant. `A` also breaks B3 ("A candidate
  that reads as a different artist or size class is REDO"): its glossy flat look does not match the painted p3 pair;
- the four split candidates below: all PASS, one clump each, one painterly style, base on the cell floor. The four
  give two shapes (tall and narrow, short and broad) with two takes of each.
- Polish, which blocks nothing: the p3b clumps are a little soft from a 2x enlargement and a bluer violet than p3a; the
  caps flare open more than a folded hood.

## The candidates (no repaint)

`split.py` cuts each p3 file into its two connected shapes (`cc.py`, alpha > 0; no straight cut), scales each shape to
fill 92% of the 256 px canvas, centres it and sets its base on row 246.

| file | from | scale |
|---|---|---|
| `VioletWimple_p3a_l.png` | left clump of `VioletWimple_p3a.png` | x1.35 |
| `VioletWimple_p3a_r.png` | right clump of `VioletWimple_p3a.png` | x1.44 |
| `VioletWimple_p3b_l.png` | left clump of `VioletWimple_p3b.png` | x2.07 |
| `VioletWimple_p3b_r.png` | right clump of `VioletWimple_p3b.png` | x2.03 |

## The question

Recommended: retire `VioletWimple_A.png`, and replace `VioletWimple_p3a.png` and `VioletWimple_p3b.png` by the four
split files. Each plant then draws one hooded clump in the painted style. Other answers: retire `A` only and keep the
twin-clump p3 files; or keep all three as they are (the item is then dropped).

On his answer, with his words or card, through the art ledger only:

```
python3 src/RimMandrake/Utils/art/art.py install TheRot RotSporeKit/Things/Plant/VioletWimple/VioletWimple_p3a_l.png --file design/concepts/TheRot/art_candidates/violetwimple_one_plant_2026-12-02/VioletWimple_p3a_l.png --owner-said "<his words>"
(the same for p3a_r, p3b_l, p3b_r)
python3 src/RimMandrake/Utils/art/art.py purge <sha of each retired file> --owner-said "<his words>" --release-keep
```

## The same fault in other Rot plants

`rot_plants_shape_census.txt` and `rot_plants_several_per_file.png`: 14 more Rot plant files hold two or three plants
side by side (AgelessCap, FlakespireFungus, FruitingBodies, Nuitae, RegenerantVeil). Several are byte-equal pairs. That
work is its own item, which names this folder.

## His answer (2026-12-02, about 6:22 PM PST)

He approved item (1) of the Conductor's art card: "Approve Mynock proposed. FanbackV_C. Neebray. and all the mushrooms.
Approved." Work bundle WB-art-mod-TheRot-20261203-022607 installed every judged cut (FruitingBodies_B_l and _B_r
included, as the card showed) with `art.py install --owner-said`. It retired every multi-plant file through the art
ledger (`artledger.retire`, bytes archived in the art store, not purged), and released his keeps on them with
`art.py release`. AgelessCap_B stays as it is.
