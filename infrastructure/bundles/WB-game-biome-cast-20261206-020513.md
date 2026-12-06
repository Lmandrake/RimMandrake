# WB-game-biome-cast-20261206-020513 (game:biome-cast)

State: done. Both members are REFUSED BY BUNDLE for the owner hold on GelatinousSlime.

| member | class | outcome |
|---|---|---|
| GELATINOUSSLIME_TITAN_CHUNK_BOMB_1 | REFUSED (owner hold) | note `REFUSED BY BUNDLE:`; home corrected to mod:GelatinousSlime |
| GELATINOUSSLIME_VAULT_SEAL_BREACH_1 | REFUSED (owner hold) | note `REFUSED BY BUNDLE:`; home corrected to mod:GelatinousSlime |

## The one group: a wrong home hid the owner hold

- Cause: a by-rule homing on 2026-11-27 (flag CANNOT TELL, "the home of its cause, 2 hops up") put six open
  tickets of held mods in game:biome-cast. `list_dispatch.held_work` reads the hold from the home or from the item's
  paths. It does not read the hold from the id or the title when the home is a `game:` home. So it read None, and
  the Workshop lane launched held work.
- Red reading, before the fix: `held_work` read None for all six tickets.
- Fix (record only, no code): `rimflow home --from` set mod:GelatinousSlime on the four GELATINOUSSLIME_* tickets
  and mod:FeverWood on the two FEVERWOOD_* tickets (published c23aa94d2f).
- Green reading, after the fix: `held_work` reads `HELD BY OWNER` for all six.
- No code change: the cause was one wrong record pass, not a reachable path for new tickets. Do not add a guard
  because of one mistake (CLAUDE.md §Known work is done directly).
- Next act: the owner lifts the GelatinousSlime hold. Then the mod's 0.2.0 run works the chunk and the vault
  breach (design/concepts/GelatinousSlime/design.md §12).
