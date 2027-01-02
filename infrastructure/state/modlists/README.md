# Mod-list swap — CHECK owns this

The live list is
`C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Config\ModsConfig.xml`.

🔴 **`ModsConfig.FULL.LATEST.xml` is the full list. Restore it for a look or a check that needs the full list.
Nothing here is authoritative about the game until it is copied back.**

⛔ **This file does not state the count, on purpose.** It moved 583 → 578 → 576 → 577
between 2026-08-13 and 00:52 on 2026-08-20 — twice within eleven minutes. Any number
written here is stale before it is read. **Count it:**

```bash
python3 -c "import xml.etree.ElementTree as ET,sys; \
print(len(ET.parse(sys.argv[1]).getroot().find('activeMods').findall('li')))" \
  infrastructure/state/modlists/ModsConfig.FULL.LATEST.xml
```

⚠️ `grep -c '<li>'` does NOT work on these files. It counts lines, and the line layout
depends on the program that wrote the file: the live file has returned **6** (2026-08-15)
and 320 for 315 mods (2026-11-23, with the 5 `knownExpansions`).
Timestamped siblings are history; `LATEST` is the one to restore.

```
python3 src/RimMandrake/Utils/modlist_swap.py --status
python3 src/RimMandrake/Utils/modlist_swap.py --minimal    # swap to the test list
python3 src/RimMandrake/Utils/modlist_swap.py --restore    # put the owner's list back
```

⚠️ **RimSort and RimWorld both write this file and neither tells the other.** A swap waits for
neither (owner, 2026-08-15; `skills/rimworld-start-prep/SKILL.md` §3). If RimSort is open, say
"hit Refresh". Re-capture FULL if the owner has changed his list since the timestamp above.

🔴 **A packageId rename does not change the mod SET, so nothing here warns you.**
Both saved lists are plain id lists with no folder, name or version beside them: an id
that no longer exists is dropped by RimWorld at startup **silently**, and every count in
this directory stays the same. `modlist_swap.py --status` shows `FULL` or `MINIMAL` if no
list was updated, and `UNRECOGNISED` if only one side was — the same word it shows when the owner adds a mod. ⇒ **After any
`packageId` change, re-capture `FULL.LATEST` from live and hand-map `MINIMAL`, in the
same commit as the rename.** The check that actually proves it is resolving every id in
a list against the `<packageId>` in every installed `About/About.xml` (Workshop root
included) — a count cannot.

---

## Twenty-two outside mods are out of every list, 2027-01-02

User card answer, Jan 1 2027 ("Which of these may go?", all four groups) plus `koth.isid` (user order, 7:06 PM PST Jan 1 2027: *"Please assess if we need with those three mods. If not drop them."* — Conductor drops it because its `koth.isid` row loads nothing today and Core infestations are banned). Twenty-two outside mods leave every kept list (`FULL.LATEST`, the `RULED_2026-10-20` lists, `manifest.FULL.json`, and `modset_builder.py` `heap_full_on_steve`/`heap_full_on_steve_half`):
- Older doubles: `unlimitedhugs.allowtool`, `unlimitedhugs.hugslib`, `kathanon.searchablemenus`, `kathanon.floatsubmenu`
- Smarter raider AI: `krkr.rule56`, `zetrith.prepatcher`
- Unused editor menus: `lordfelix.rimcontrol`, `bs.xenotypespawncontrol`, `co.uk.epicguru.factionloadout`, `com.makeitso.configurabletechprints`, `mlie.incidentdisabler`, `azravos.factioncustomizer`, `hali.modifylandingtile`, `m00nl1ght.unofficialupdates.preparelanding`, `alleykat.persistentprecepts`, `plusblankplus.scenarioamenderfork`, `funkyshit.mods.worldedit.alpha`, `snobi.mutatorworldicons`, `scorpio.resourcedictionary`
- Menu themes, backstories: `arandomkiwi.rimthemes`, `vanillaexpanded.vanillabackstoriesexpanded`
- Dead ID: `koth.isid`

FULL.LATEST: 305 → 283 active mods; 236 → 214 outside mods. Cleaned our side: removed `CaiFogOff` (code, Mod Setting, `Krkr.rule56` `loadAfter`, rebuilt `RimMandrakePatches.dll`), removed `Configurable Techprints` `FindMod` guards and `krkr.rule56` CCTV rows/`forceLoadAfter` from `ResearchRetag`, and verified all 3 founder VBE backstories were already ported into `PawnFlavor` (`Backstories_Founders.xml`). Installed Workshop folders stay untouched on disk. The launch step (`every_list_mods.py ensure`) strips all 22 from older/savegame lists.
Check: `python3 src/RimMandrake/Utils/retired_in_lists.py check`.

## Six outside mods are out of every list, 2027-01-01

User order, 7:06 PM PST Jan 1 2027: *"Please assess if we need with those three mods. If not drop them. Isid. Stairs. Beardadjustment. I can tell you that last one we don't. Stairs is something I'd like you to assess to see if it would help some of our builds or if our custom graphics remove the need."* / *"Use Gemini to assess any of the previously used mods we don't need anymore. Shrink that dependency list!"*
After a full 242-mod audit and an adversarial second look, six mods leave every kept list (`FULL.LATEST`, `MINIMAL`, the `RULED_2026-10-20` lists, `manifest.FULL.json`, and `modset_builder.py` `heap_full_on_steve`): `kem.beardadjustment`, `kutte.stairs`, `biomesteam.coreframework`, `zal.biomeskit`, `teiwaz.gtgtradercore`, and `rwnodetree.rwplanetatmosphere` (FULL.LATEST: 311 → 305 active mods; 242 → 236 outside mods). `koth.isid` stays for the user's call (`HIS`: Workshop 3551839891 is installed and 1.7-ready under its renamed packageId `Koth.InfestationsSpawnInDarkness`, does not break SandBusters, and non-Core infestations still fire). Installed Workshop folders stay untouched on disk. The launch step (`every_list_mods.py ensure`) strips all six from older/savegame lists.
Check: `python3 src/RimMandrake/Utils/retired_in_lists.py check`.

## Yayo's Combat is out of every list, 2026-12-27

User card, about 1:12 AM PST: "It goes, we rebuild its animations". `mlie.yayoscombat3` was in two kept lists: `FULL.LATEST` and
`manifest.FULL.json`. `mlie.yayoscaravan` and `mlie.yayosmeteor` are other mods of the same author and stay. The mod stays installed
on disk. The launch step (`every_list_mods.py ensure`) takes it out of any list that a game is about to load, a dated list and a
savegame's list included. Armour numbers that were counted with it on do not hold any more: the Arms build counts them again.
Check: `python3 src/RimMandrake/Utils/retired_in_lists.py check --machine`. To undo: `git revert` the commit of this entry (item
`RIMMANDRAKE_BUILD_PASSES_AGAINST_HIS_CARD_ANSWERS_OF_DEC_27`).

## The old face mods are out of every list, 2026-12-23

User card, about 10:35 AM PST, on when the ten old face mods leave: "Now". Of the ten, only `nals.facialanimation` was in a kept
list: `FULL.LATEST`, `SHIP.RULED_2026-10-20`, `manifest.FULL.json` and HanSolo's FirstLanding and Arms lists. `MINIMAL` lost
`sarg.alphabiomes` in the same edit (retired 2026-10-18, still named there). The mods stay installed on disk. Dated and backup
lists in this folder are history and still name them: the launch step (`every_list_mods.py ensure`) takes them out of any list
that a game is about to load. Check: `python3 src/RimMandrake/Utils/retired_in_lists.py check --machine`. To undo: `git revert`
the commit of this entry (item `RIMMANDRAKE_TAKE_THE_TEN_OLD_FACE_MODS_OUT_NOW`).

## Rings back on FULL.LATEST, 2026-10-20

`rwnodetree.rwplanetatmosphere` (RW - Planet Atmosphere, Workshop 3272330410) added right after
`mandrake.rut.empirepursuit`, live and in `FULL.LATEST`. Owner: *"I would also like to add back the
Rings when we bring back the larger mod list."* Item: `PLANET_RINGS_RESTORE_DEBRIS_STILL_IN_ORBIT`.
Not added to the SHIP list (he has not said the Rings ship).

## 🔴 CURRENT MOD SET — three-tier packageId rename, 2026-08-31

**Both saved lists held PRE-RENAME packageIds** (`RENAME_VERIFY_WINDOW_1`, FOUNDRY).
Naming Phase 2 renamed 23 of our 24 active `mandrake.*` ids to `mandrake.<tier>.<name>`
and rewrote the live `ModsConfig.xml` — but neither saved snapshot was updated, so a
`--restore` would have written 23 dead ids and silently deactivated every renamed mod of
ours, and the 19-mod `MINIMAL` list would have loaded without Inhabited, JawaIonWeapons
or Droidworks.

- `FULL.LATEST.xml` re-captured from live (md5 `e9819939`, 585 mods either way). The
  pre-rename file is preserved at `ModsConfig.FULL.20260830_pre_rename.xml`.
- `MINIMAL.xml` hand-mapped: `mandrake.inhabited` → `mandrake.rm.inhabited`,
  `mandrake.jawaionweapons` → `mandrake.rsw.ionweapons`, `mandrake.droidworks` →
  `mandrake.rsw.droidworks`.

**Live is the authority here, and it was checked rather than assumed:** all 24 `mandrake.*`
ids in the live file resolve to an installed mod's own `About.xml` packageId, the
non-`mandrake` 561 entries are byte-order-identical to the pre-rename list, and the
old↔new mapping is 23-for-23 with `mandrake.jawa.patches` deliberately unrenamed
(Jawa_Patches is parked for Phase 3).

| out (23, pre-rename) | in (23, renamed) |
|---|---|
| `mandrake.inhabited` · `mandrake.jawafactionslate` · `mandrake.jawaplantgrowth` · `mandrake.jawarules` · `mandrake.msedroidfix` · `mandrake.empirepursuit` · `mandrake.strandedquest` · `mandrake.ashkarrlandmarkart` · `mandrake.sauridfrillfix` · `mandrake.jawavoice` · `mandrake.gravshipastronautfix` · `mandrake.planetpresetprime` · `mandrake.toolbeltfix` · `mandrake.blastdoorframeasyncfix` · `mandrake.researchkiteastfix` · `mandrake.desertvehiclereskin` · `mandrake.jawa.doctrine` · `mandrake.starwarsraces` · `mandrake.jawa.armoury` · `mandrake.jawaikee` · `mandrake.jawaionweapons` · `mandrake.jawapawnflavor` · `mandrake.rimdefdump` | `mandrake.rm.inhabited` · `mandrake.rut.factionslate` · `mandrake.rut.plantgrowth` · `mandrake.rsw.jawarules` · `mandrake.rsw.msedroidfix` · `mandrake.rut.empirepursuit` · `mandrake.rm.strandedquest` · `mandrake.rut.ashkarrlandmarkart` · `mandrake.rm.sauridfrillfix` · `mandrake.rsw.jawavoice` · `mandrake.rm.gravshipastronautfix` · `mandrake.rm.planetpresetprime` · `mandrake.rm.toolbeltfix` · `mandrake.rsw.blastdoorframeasyncfix` · `mandrake.rm.researchkiteastfix` · `mandrake.rm.desertvehiclereskin` · `mandrake.rut.doctrine` · `mandrake.rsw.starwarsraces` · `mandrake.rsw.armoury` · `mandrake.rsw.jawaikee` · `mandrake.rsw.ionweapons` · `mandrake.rut.pawnflavor` · `mandrake.rm.rimdefdump` |

---

## 🔴 CURRENT MOD SET — empirepursuit fork swapped in, 2026-08-30

**`FULL.LATEST.xml` was stale against live** (`FOUNDRY`, found while prepping a
Droidworks quicktest — `which_is_live()` read UNRECOGNISED). The divergence was the
already-known `EMPIRE_PURSUIT_SURVEY_SHADOW_1` fork swap, done live on 2026-08-29 with
its own pre-swap backup already saved (`ModsConfig_2026-08-29_pre_empirepursuit_swap.xml`,
byte-identical to the stale `FULL.LATEST`) — never propagated to `LATEST` until now.
Re-captured from live (md5 `41cda74e`), 585 mods either way.

| out (1) | in (1) |
|---|---|
| `matathias.ruthlessmechanoids` | `mandrake.empirepursuit` |

## 🔴 CURRENT MOD SET — two aesthetic mods added, 2026-08-29

**The owner added two aesthetic mods via RimSort and re-sorted** (BENCH, at his
instruction). `ModsConfig.FULL.LATEST.xml` holds the result and is byte-identical
to the live `ModsConfig.xml` (md5 `3c40801c`). The predecessor is preserved at
`ModsConfig.FULL.20260826_070210.xml`.

| out (0) | in (2) |
|---|---|
| | `mlie.showmeyourhands` |
| | `meathax.showmeyourtools` |

The re-sort moved 407 relative positions but broke no ordering we depend on: every
`mandrake.*` mod still loads after its declared targets (`mandrake.msedroidfix`
before Droid Depot is deliberate — its own About.xml documents why loose-file art
needs no load order), and `mandrake.rimdefdump` is still dead last. The official
dump re-freeze against this list waits on the next full cold load
(`OFFICIAL_DUMP_REFREEZE_1`).

## 🔴 Superseded — the worldmap/terrain texture swap, 2026-08-20

**The owner changed the worldmap and terrain texture mods.** `ModsConfig.FULL.LATEST.xml`
holds the result and is **byte-identical to the live `ModsConfig.xml`** (md5 `5cb68571`,
both 00:52). The 578-mod predecessor is preserved at
`ModsConfig.FULL.20260819_201527.xml`.

⚠️ **This settled in two steps, and the first was recorded here as final — it was not.**
At 00:41 the swap read 578 → 576 with four mods out. At 00:49 `zal.worldmapenhanced`
was put back, and a RimSort re-sort at 00:49 changed the ORDER without changing the set
(`PRESWAP.resort_20260820.xml`, same 577 mods, different md5). **The net is three out,
two in.**

| out (4) | in (2) |
|---|---|
| `noxilie.regrow.wmb.advancedbiomes` | `grimterra.terrainretexturemod` |
| `noxilie.regrow.wmb.alphabiomes` | `grimterra.worldmap` |
| `noxilie.regrow.wmb.morevanillabiomes` | |

⇒ **578 → 577.** ~~`zal.worldmapenhanced`~~ was removed at 00:41 and **restored at
00:49** — it is IN. Any doc quoting 583, 578 or 576 is stale.

✅ **This cannot have orphaned a biome, and that was checked rather than assumed.** All
four departing mods define **zero `BiomeDef`s** — they are pure texture packs (127, 93,
63 and 231 PNGs respectively, no `Defs/` biome entries). So no biome defName left the
game, the hand-authored planet's tiles still resolve, and the three `world/*.rws` files
hold no reference that died with them.

⚠️ **What a texture swap CAN still do:** a loose PNG at the same texture path is resolved
by LOAD ORDER, not by intent, and a texture that loses to another texture **produces no
log line at all**. If the world map or terrain looks wrong after this, that is an
ordering question, not a missing-file question — see `skills/rimworld-start-prep/`.

⚠️ `ModsConfig.FULL.20260819_201527.xml` is **no longer a duplicate** of `FULL.LATEST`
(it was, until this change). `queue/BUILD.md` B-SWAP1 says otherwise; that half of the
item is now void — it is the only copy of the 578 list.
