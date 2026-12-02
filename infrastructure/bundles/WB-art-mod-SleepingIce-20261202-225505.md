# Work bundle WB-art-mod-SleepingIce-20261202-225505 (art:mod:SleepingIce)

| ticket | class | outcome | commit | live reading |
|---|---|---|---|---|
| TELLUROX_FACINGS_REDRAW_ALWAYS_SIDEWAYS | REAL | fixed: body Graphic_Multi; east = owner-kept picture mirrored; south/north drawn, fresh art judge PASS (design/concepts/SleepingIce/art/tellurox_facings_judge_2026-12-02.md); saddlebags refit per facing; Tellurox off facing_art_owed.json | 7f05043ff20e | UNRUN: SleepingIce is not an advancing mod; the art ruling of 2026-12-02 (standing_rulings.md §Art runs on its own schedule) moves art and its def lines only, live runs stay held |

- Acceptance check (shape part 1): red on the base (rc 1, Graphic_Single and no facings), green after the fix.
- The sweep part held already: facing_art_census.py --check green; the other one-picture creatures stay on CREATURE_FACINGS_REDRAW_ONE_PICTURE_ZOO.
- Fresh reader of 7f05043ff20e: PASS on facing_art_owed.json; on RM_Tellurox.xml it found an older fault (juvenile butchery gave adult shell plates) and repaired it at 70ce2160dc.
- Live command when SleepingIce runs live: spawn RM_Tellurox on any game with SleepingIce deployed, set rotation north/south/east, read its body graphic class and texture path (expect Graphic_Multi, RM_Tellurox_<facing>).
