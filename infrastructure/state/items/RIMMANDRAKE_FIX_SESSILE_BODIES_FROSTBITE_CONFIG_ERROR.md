# RIMMANDRAKE_FIX_SESSILE_BODIES_FROSTBITE_CONFIG_ERROR

## spec
Seen by the live check run of work bundle WB-game-world-map-20261210-054208 (ArchSmall, RimWorld 1.7.5028, tier
`pyrelands`, Player.log of 2026-12-09 21:51 PST):

    ERROR [Verse] Config error in RM_Bivalve: no parts vulnerable to frostbite
    ERROR [Verse] Config error in RM_SessileLattice: no parts vulnerable to frostbite

`BodyDef.ConfigErrors` refuses a body in which no part's `BodyPartDef` has `frostbiteVulnerability` above 0. Both
bodies are in `src/RimMandrake/TerminalBiomes/Defs/Bodies/RM_ChillSessileBodies.xml` (the Chill's two sessile animals,
owner 2026-12-05). Give one exposed part of each body a part def that can take frostbite (or a part def of our own with
`frostbiteVulnerability` above 0), keeping the bodies' design (no head, no legs, no mouth). The control store holds
no hold on TerminalBiomes (`mod_owner_hold.py show`, 2026-12-09); Pyrelands is the only biome mod that advances
(CLAUDE.md), so this fix rides TerminalBiomes' next build.

## criteria
- C1 L1: a load that holds TerminalBiomes writes no `Config error in RM_Bivalve` and no `Config error in
  RM_SessileLattice` line to Player.log.

## verify
Record with `rimflow verify RIMMANDRAKE_FIX_SESSILE_BODIES_FROSTBITE_CONFIG_ERROR --criterion C1 --result pass|fail
--evidence <Player.log copy>`.

## refs
file: src/RimMandrake/TerminalBiomes/Defs/Bodies/RM_ChillSessileBodies.xml
def: BodyDef/RM_Bivalve
def: BodyDef/RM_SessileLattice
