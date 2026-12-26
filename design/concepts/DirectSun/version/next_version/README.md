# DirectSun: next version (after 0.1.0)

Divergent work: anything that shifts or extends the 0.1.0 vision (`../vision.md`). Each entry carries its scope, the user's own words whole, the card record, and what the next version owes. **Protected: append-only for agents; removing an entry is the user's call.** Nothing here changes a 0.1.0 bar.

## Shade dims the cell

- **What:** Direct Sun shade lowers the base game's own cell illumination (`lit %`) by writing the glow grid in shaded cells, so shade looks and counts as darker and the cell readout never states two contradictory luminosities (such as `"Brightly lit (100%) · Direct Sun: shaded (lee)"`).
- **Source line:** `RIMMANDRAKE_DIRECT_SUN_FROM_HIS_DEBUG_SITTING_OF_2026_12` (the user's debug sitting of 2026-12-14 at a lone snagroot, tile 110770, cell 60,60; card answered 2026-12-15T06:17:13Z).
- **Status of the three sitting items:**
  1. **Shade dims the cell (this entry — next-version scope):** decided by the user's card answer below; not yet implemented in 0.1.0. Owes full retesting of plant growth, mood, and night-vision effects everywhere once glow-grid dimming is built (`needs retesting`).
  2. **Drawn shadows follow the fixed sun (built in `e8215e2d03`):** the second question on the same card picked `Follow the fixed sun (Recommended)`; already implemented in `e8215e2d03`, carries `needs your look` into Direct Sun's next live walk with the user.
  3. **Leafless snagroot canopy check (built in `985776147d`):** `src/RimMandrake/CreatureBehaviors/live_tree_crowns.py:113` fixed so a leafless tree gives no crown claim.
- **Acceptance test (for the next version):** in a sunlit map with a solid wall or leafy tree casting Direct Sun lee shade, a shaded cell's game glow / `lit %` reads lower than the adjacent unshaded sunlit cell (`jawa/glow_at`), and the cell readout shows no `"Brightly lit (100%)"` contradiction in full shade; offline and live tests verify plant growth, mood, and night-vision behaviour in dimmed shade, followed by the user's live look.

### The user's words (2026-12-14 debug sitting, whole)

From `infrastructure/state/ledger/events/OWNER.jsonl` on `RIMMANDRAKE_DIRECT_SUN_FROM_HIS_DEBUG_SITTING_OF_2026_12`:

- `tsn=1797316776221919656`: “Just show me the tree and colonists for a moment, so I can see the geometry and confirm a sanity check please”
- `tsn=1797316783212676852`: “The snagroot is a leafless tree from the toxic lands. It should be leafless. And I currently see the sun in the NW, and a shadow casting from the tree to the SE. [Image #1] That doesn't sound like what you wrote for the Lee at all. Weirdly I see "direct sun" in all cells around it. There appears to be no shade at all, despite what the shadows on the map indicate. Everything seems mismatched.”
- `tsn=1797316790012389076` (and filing `tsn=1797315124622553518`): “Aha. You are right. There are TWO stated luminosities [Image #3] one is the shading that is indeed directly north. The other is the illumination (brightly lit). That's confusing to be in brightly lit full shade.”
- `tsn=1797316796769765281`: “Anything more to walk on this test? If not, release it, and let's go to the next one. Question card me if that makes sense in the meantime while it sets up”
- `tsn=1797316804368442009`: “Run it  a few more times. Let's see how often it fails”

### What the card said (answered 2026-12-15T06:17:13Z, `toolu_01PCxbQEybn5A2TTkWxJzLNN`)

**Question:** [owner-asked] At the lone tree tonight the cell readout said "Brightly lit (100%) · Direct Sun: shaded (lee)". Direct Sun was built to leave the base game's "lit %" alone and keep its own shade value beside it (shade only lowers the sun's share for crops and solar panels). You called it confusing to be brightly lit in full shade. (Hard to read? Type STE, Binding or Both for a rewrite.) How should a shaded cell read in Direct Sun's next version?
**Picked:** Shade dims the cell
**Its description:** Why: shade should look and count as darker. Buys: the game's own lit % drops in shade, so the picture, the number and the effects agree. Costs: writing the glow grid, which the mod avoided on purpose; it changes plant growth, mood and night-vision effects everywhere and needs retesting.
**Other options:** One merged line (Recommended) · Keep both, rename · Leave it as it is

**Question:** At the same tree the drawn shadow fell south-east, while Direct Sun's shade, heat and readout all lay due north. The drawn shadow is the base game's clock shadow, which swings through the day; the world's sun is meant to stand still. Only the mountain band and one big tree type have a drawn shadow that follows the fixed sun. What should drawn shadows of ordinary things do in the next version?
**Picked:** Follow the fixed sun (Recommended)
**Its description:** Why: the picture should agree with the shade a colonist feels. Buys: every tree, wall and pawn shadow points down-sun and stays there, with length by sun height. Costs: a patch on the base game's shadow drawing for all things; risk with other mods that touch shadows; needs your look. Recommended: the mismatch shows on every map.
**Other options:** Hide base shadows · Only trees and walls · Leave base shadows

**Owed by this card:** `needs retesting` (carried by this next-version entry for glow-grid dimming); `needs your look` (carried to Direct Sun's next live walk with the user, covering `e8215e2d03` fixed-sun shadows and glow-grid dimming once built).
