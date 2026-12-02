# Work bundle WB-art-mod-SWBestiary-20261202-204542: evidence (2026-12-02, SteveDesktop)

Def dump used by `facing_scale_lint.py`: Archmagi capture `2026-11-27T16-32-44Z` (BodyDef, ThingDef, PawnKindDef),
copied to SteveDesktop scratch and read through `RM_GAME_USERDATA` (SteveDesktop holds no DefDump).

## BESTIARY_ART_FIX_CRATE_FOR_A_FACE: each claim read against the art of now

The claims come from the 2026-11-05 judge verdicts on the picks_dessicated sheet
(Archmagi `D:\ClaudeWork\rimmandrake\DESSICATED_SHEET_FIX_SERVED_ALL_STALE\judge_out_{0,1}.json`). A letter in the claim
is a sheet column. Most columns were candidates, not the art that ships.

| claim | what the verdict named | state now |
|---|---|---|
| crate stand-in: Tach B north, Thranta B south, Veermok B south | column B = `donorart_*_v1` candidates | never installed. The shipped Tach N, Thranta S and Veermok S are painted creatures (last changed eafa695642 2026-11-01, 1b50f5335f 2026-10-15, eafa695642), before the filing |
| Tibidee C is a rock beast | column C = `gapall_Tibidee_v1` candidate | never installed. The shipped Tibidee is the winged creature |
| blank FLYING lanes: Brezak, Thranta, Tibidee | the sheet column rendered blank | the flip-books exist and draw (ed75549d6a 2026-10-20, 4 frames x 3 facings each). The blank was the sheet's render |
| flat placeholder S/N beside painted E: Boarwolf young, HarvesterBeetle young, Mastmot female | the in-game column | FIXED: Boarwolf_j and Mastmot_f by 1e5be1651f (2026-11-05 20:20 PST, after the filing at 10:48 PST); HarvesterBeetle_j by 19afcf2b79 (2026-11-28) |
| Torton E (adult female) flat south | column E = a candidate | the shipped Torton_f south was painted at the filing commit too (check below: ok at base) |

Acceptance check (a flat icon reads a high share of equal neighbouring pixels, `placeholder_detect.pixel_metrics`
`smooth`; each facing must be within 0.15 of east's). `placeholder_detect.py file` reads all eight flat icons of
2026-11-05 as `real`, so that detector is blind to this class.

At the filing-time commit `53a855b5d228ef8a20cf268986188965f13a1f4f` (exit 1):

    BAD Boarwolf/Boarwolf_j: gap 0.284 {'east': 0.15, 'south': 0.434, 'north': 0.316}
    BAD HarvesterBeetle/HarvesterBeetle_j: gap 0.417 {'east': 0.214, 'south': 0.631, 'north': 0.603}
    BAD Mastmot/Mastmot_f: gap 0.360 {'east': 0.241, 'south': 0.601, 'north': 0.207}
    ok  Torton/Torton_f: gap 0.039 {'east': 0.175, 'south': 0.147, 'north': 0.136}

Now (exit 0):

    ok  Boarwolf/Boarwolf_j: gap 0.027 {'east': 0.196, 'south': 0.169, 'north': 0.183}
    ok  HarvesterBeetle/HarvesterBeetle_j: gap 0.109 {'east': 0.214, 'south': 0.284, 'north': 0.323}
    ok  Mastmot/Mastmot_f: gap 0.091 {'east': 0.331, 'south': 0.24, 'north': 0.279}
    ok  Torton/Torton_f: gap 0.058 {'east': 0.265, 'south': 0.207, 'north': 0.211}

## The region: the same defect class is still live in other sets

A scan of every three-facing set under `src/` (2,426 sets) for the largest smooth gap between east and south/north,
each candidate then looked at by eye. Real mixed sets (one creature drawn as a painted picture in one facing and a
flat outlined icon in another), each named by a def:

| set | mixed how | owner keep |
|---|---|---|
| SWBestiary `swanimals/Acklay/AcklayA` | painted E, flat S/N | none |
| SWBestiary `swanimals/Acklay/Acklay_Swimming` | painted E, flat S/N | none |
| SWBestiary `swanimals/Dianoga/Dianoga_Swimming` | painted E, tiny flat S/N | none |
| SWBestiary `swanimals/Klorslug/Klorslug_j` | painted E, flat S/N | yes (2026-10 sheets; "accept all art as currently rendered ... We will re review at a later time") |
| SWBestiary `swanimals/PekoPeko/PekoPeko_m_Flying_1` (flyer flip-book) | painted E, flat S/N | yes (same) |
| SWBestiary `swanimals/Blixus/Blixus_Swimming` | flat E, painted S/N | yes (same) |
| UtinniPatches `Things/Pawn/Animal/landopus/landopus` | painted E, flat S/N | not read |

Looked at and NOT mixed (one style in every facing; the smooth signal alone flags them): AcklayA_Swimming,
FrilledGorg_j, RM_Protosolpuga, RM_Eesh, RM_Baseopsis, the Droidworks bays, the FlowWorks ladders. So the smooth gap
is a lead, not a verdict; no gate is built on it.

## The three facing tickets

`facing_scale_lint` acceptance tests (the ones on each ticket), run 2026-12-02: all three FLAG (exit 1).

- RSW_Mynock: `facing_scale_lint.py fix --dry-run` (a pure translation of E, S and N to one feet row) turns all three
  lint rows `ok` (exit 0), measured with the fixed files in place. The south picture (1597dc451316) carries a keep
  recorded per ruling `MYNOCK_REGEN_INSTALL_NEEDS_GRAPHIC_MULTI`, an agent item ("delegated: art-eval") with no
  owner words or card. `art.py correct-keep` releases such a keep on a Conductor ruling only.
- RSW_Neebray north and RSW_Fanback `FanbackV_C` north: every facing is kept, recorded by an install under the card
  "2026-10-26 card → Art audit across all creatures". A replacement is the owner's act. At true scale the FanbackV_C
  north creature is visibly smaller than its south (real). The Neebray north has the south's wingspan; its smaller
  area is the belly that a back view does not show (recommend a keep with a waiver row).
