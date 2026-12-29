# Ash'karr loadscreen: world-map colour to orbital reality

Item `PLANETARY_LOADSCREEN_RENDERS_2`, spec step 2. Every biome on `world/ASHKARR_WORLDMAP_tiles.csv` (the record, not the
live planet), the colour its face wears in the seeds (`biome_worldfaces.py`, base colour), and what the ground would look
like from orbit, written from the palette of its frozen sheet. `src/RimMandrake/Utils/art/loadscreen_candidates.py` reads
this table into the prompt and refuses a missing biome. Names are the record's; `world_beauty_render.py` maps them to faces.

Planet facts carried by the prompt: tidally locked (substellar point at 0,0; terminator 90 degrees of arc from it); one
sun, never a binary pair; a desert world, not Mars: pale ochre sand and salt rather than a rust-red disc, with an equatorial
war-debris ring at 1.4 to 2.0 planet radii (`deployed/config/Mod_3272330410_AtmosphereMod.TRUE-GLORIOUS-RING.xml`). The sun
lies in the ring plane, so the ring throws no broad shadow band across the disc.

| record biome | face | seed colour | seen from orbit | frozen sheet |
|---|---|---|---|---|
| RUT_ExtremeDesert | Stillsand | pale tan | pale gold and bone dune sheets, machined-regular ripple, glass glints, utterly dry | `old-designs:design/concepts/Stillsand/rewrite_choices.md` (old Stillsand Deep Desert sheet; deleted 2026-11-28; §6 kept verbatim in old-designs:design/concepts/Stillsand/old_text_carried_2026-11-28.md) |
| RUT_Desert | LongShade | warm tan | amber and ochre sand with rust outcrops and long cool blue shadows near the terminator | `old-designs:design/concepts/LongShade/rewrite_choices.md` (old Long Shade sheet; deleted 2026-11-28) |
| RUT_AridShrubland | LeaningScrub | olive tan | root-bound dun crust with a dusty grey-olive scrub fuzz | `old-designs:design/concepts/LeaningScrub/rewrite_choices.md` (old Leaning Scrub sheet; deleted 2026-11-28) |
| RUT_Wasteland | Wasteland | putty grey | salt white and ash-grey flats with vitrified black-green scars | `old-designs:design/concepts/Wastes/rewrite_choices.md` (old Wastes sheet; deleted 2026-11-28; §8 and §10 kept verbatim in old-designs:design/concepts/Wastes/old_text_carried_2026-11-28.md) |
| RUT_CrackedLands | CrackedLands | brick red | grey-white cracked clay pans with red-brown flood stain | `old-designs:design/concepts/CrackedLands/rewrite_choices.md` (old Cracked Lands sheet; deleted 2026-11-28) |
| RUT_RustCathedral | RustCathedral | deep rust with dark grid | rust film over a dark buried metal lattice, a vast derelict machine plain with verdigris streaks | the_rust_cathedral.md |
| RUT_Scarlands | Warscar | dark mauve-brown | black glassed war scars with rust and acid-bright pools | `old-designs:design/concepts/Warscar/rewrite_choices.md` (old Warscar sheet; deleted 2026-11-28; §GM kept verbatim in old-designs:design/concepts/Warscar/old_text_carried_2026-11-28.md) |
| RUT_TheForge | Forge | charcoal | basalt black and obsidian with thin glowing red lava seams under ash grey | `old-designs:design/concepts/TheForge/rewrite_choices.md` (old Forge sheet; deleted 2026-11-28; §6 and §8 kept verbatim in old-designs:design/concepts/TheForge/old_text_carried_2026-11-28.md) |
| RUT_TheScald | Scald | turquoise | a perfectly round crater ocean, scald cyan water with boiling white steam and a dark basalt rim | the_scald.md |
| RUT_Greentide | Greentide | saturated green | dense wet jungle of every green with white steam and black mud | `old-designs:design/concepts/Greentide/rewrite_choices.md` (old Greentide sheet; deleted 2026-11-28) |
| ZBiome_Grasslands | Pyrelands | khaki | grass-gold plains crossed by migrating ash-black burn bands and week-old green regrowth | the_pyrelands.md |
| RUT_WeepingStones | WeepingStones | bone white | bone-white sunlit stone with wet black streaks and green held in shade | `old-designs:design/concepts/WeepingStones/rewrite_choices.md` (old Weeping Stones sheet; deleted 2026-11-28; §12 and the claim law kept verbatim in old-designs:design/concepts/WeepingStones/old_text_carried_2026-11-28.md) |
| RUT_Contagion | Contagion | dusty rose | red water and red fog over grey-white husk ground | `old-designs:design/concepts/Contagion/rewrite_choices.md` (old Contagion sheet; deleted 2026-11-28) |
| RUT_Webwork | Webwork | dark green | every dark green veiled in dead white silk | `old-designs:design/concepts/Webwork/rewrite_choices.md` (old Webwork sheet; deleted 2026-11-28) |
| RUT_Miasma | Miasma | muddy olive | muck-brown and mangrove green swamp with salt crust on its sea edge | `old-designs:design/concepts/Miasma/rewrite_choices.md` (old Miasma sheet; deleted 2026-11-28) |
| RUT_FeverWood | FeverWood | moss green | a raised table of living-wood brown and moss green forest | `old-designs:design/concepts/FeverWood/rewrite_choices.md` (old Fever Wood sheet; deleted 2026-11-28) |
| RUT_TwilightSea | TwilightSea | deep navy | a torn, elongated dark sea, deep green and kelp-bronze water, near the terminator | the_twilight_deep.md |
| RUT_GreySea | GreySea | slate blue | a torn, elongated grey sea, salt-encrusted and shrinking, bone-pale shoals, near the terminator | the_grey_deep.md |
| RUT_PoisonForest | Cauldron | slate olive | wet black and slate ground with bone-pale forest, a dark margin against the ochre | `old-designs:design/concepts/Cauldron/rewrite_choices.md` (old Cauldron sheet; deleted 2026-11-28) |
| RUT_Sump | Sump | near black | every black, wet and glassy, with amber horizon glints | `old-designs:design/concepts/TheSump/rewrite_choices.md` (old Sump sheet; deleted 2026-11-28) |
| RUT_BlueDesert | BlueDesert | slate blue-grey | pale blue-white water-ice sand and blue ice fields in dim twilight | `old-designs:design/concepts/BlueDesert/rewrite_choices.md` (old Blue Desert sheet; deleted 2026-11-28) |
| RUT_TheRot | TheRot | violet | wet dark ground under bone white, lilac and milk-white growth with faint glow-blue and lantern gold | `old-designs:design/concepts/TheRot/rewrite_choices.md` (old Rot sheet; deleted 2026-11-28; §7b kept verbatim in old-designs:design/concepts/TheRot/old_text_carried_2026-11-28.md) |
| RUT_NightsideIce | SleepingIce | pale grey | dirty white ice sheet over blue-black rock at the fractures, faint aurora | `old-designs:design/concepts/SleepingIce/rewrite_choices.md` (old Sleeping Ice sheet; deleted 2026-11-28) |
| RUT_Umbra | Umbra | dark slate | dark frozen nightside under perpetual green and violet aurora | the_propane_lakes.md |
| RUT_ForsakenCrags | Abyss | black | obsidian-black crags with rime-frost grey and tiny glow-blue points | `old-designs:design/concepts/Abyss/rewrite_choices.md` (old Abyss sheet; deleted 2026-11-28) |
| RUT_Slime | Slime | yellow-green | translucent green and amber living film over dark ground | `old-designs:design/concepts/GelatinousSlime/rewrite_choices.md` (old Slime sheet; deleted 2026-11-28) |
| RUT_PropaneLake | Chill | night blue | black mirror lakes of liquid fuel, frost white at the edges, aurora reflected | the_propane_lakes.md |
