# RIMMANDRAKE_MATCH_HEAVY_JETTY_CABLE_TO_HIS_BRIDGE_PICK — the heavy jetty draws the same cable as the heavy bridge

Caused by `RIMMANDRAKE_INSTALL_FLOWWORKS_ART_PICKS_HE_GAVE_PLAIN_SWAPS` (4da9e52be1). That run gave the heavy bridge his
2026-11-29 picks (Scrapper: a thin steel wire rope, cableThick 0.0425; Industrial: a black steel cable, 0.05) and left
the heavy jetty on the old chain (0.114) and the old thick black rope (0.081).

## refs
file: src/RimMandrake/FlowWorks/Defs/Pits/ThingDefs/RM_SuspensionStyles.xml
new: src/RimMandrake/FlowWorks/selftest_flowworks_heavy_jetty_cable.py
file: src/RimMandrake/FlowWorks/selftest_flowworks_deck_strips.py
def: ThingStyleDef/RM_SuspensionJetty_Heavy_Scrapper
def: ThingStyleDef/RM_SuspensionJetty_Heavy_Industrial
tier: flowworks

## spec
1. `RM_SuspensionJetty_Heavy_Scrapper` and `RM_SuspensionJetty_Heavy_Industrial` draw the same `cable` texture and the
   same `cableThick` as `RM_SuspensionDeck_Heavy_Scrapper` and `RM_SuspensionDeck_Heavy_Industrial`.
2. The cable textures are the ones already installed through the art ledger by 4da9e52be1 (RM_Cable_WireScrapper,
   RM_Cable_WireIndustrial). No new picture is made, so no new art install is owed.
3. Every other style keeps its cable.

## verify
`python3 src/RimMandrake/FlowWorks/selftest_flowworks_heavy_jetty_cable.py` (red before the def change) and its
`--canfail`; `selftest_flowworks_deck_strips.py`, `selftest_flowworks_art_picks_1129.py`, `selftest_flowworks_jetty_seams.py`
stay green.

## criteria
- the heavy jetty cable equals the heavy bridge cable in the Scrapper and Industrial looks (the selftest above).
