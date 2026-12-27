# The campaign — Flight of the Utinni

**RimWorld 1.7, all five expansions enabled** (Anomaly's *storyline content at
zero* — its creatures and abilities remain a reskin library [owner 2026-08-13]).
Players receive **one fixed mod list and one hand-made frozen world as a
savegame**; never design for other mod lists or for a game without every DLC.
There is **no worldgen in any version** [owner 2026-08-15/18].

## Premise

A Jawa scavenger clan on the desert world **Ash'karr** breaks into the oldest
hulk in a Hutt discard yard — an ancient Rakatan vessel, a wreck
in a scrap yard — and wakes it by pressing a Jawa-patterned mind into
its ancient core. The ship is a factory ship of Rakatan technology, a wreck
(his words, 2026-12-24); its old name is **Kolyska**, "Cradle". The clan restores
it with the wrecked pieces of its machine factory; the clan paints **The Utinni**
on its flank and the machine has never once answered to it. The campaign opens
with the alarm ringing [owner 2026-12-20]; the clan came only to strip the ship, and "the ship woke by itself" [owner 2026-12-26, by card]. The
founders have a few hours to take fuel from nearby husks, fix wiring and launch. (Why they plugged in a mind core at all: "To see what still works", owner card 2026-12-27.)
From then on the ship is home, the Hutts are furious and the Empire watches
from orbit. **Keeping it flying is the campaign.**

Feel: Firefly / Battlestar Galactica / Oregon-Trail-in-space / a scientific
expedition crossing an unexplored world.

## The loop

Land → choose objectives → temporary camp → explore → gather → improve the ship
→ enemy pressure rises → **decide what to leave behind** → launch → repeat. The
permanent colony lives aboard; planetary camps are disposable. Small crew
(about 5 to 7: picked by the Conductor, 2026-12-23). No tile is self-sufficient (the four-axis terrain schema, `02_world.md`)
— the slices only add up if you keep moving, *which is the campaign*.

## The pillars

1. **Anti-exponential.** The gravship + its onboard industry are the ONLY
   sanctioned scalable trees. Everything else is a fixed identity, a finite or
   quest-gated reward, or flavor — never a parallel ladder. This is why
   psycasting, gene-shopping, the mechanitor ladder, fluid ideology and royal
   permits are forbidden as *player* systems.
2. **No arms race (§19.5).** Enemy danger is qualitative capability — smarter
   AI, coherent tactics, distinct rosters — never stat inflation.
3. **The 7-question test** gates every mod/subsystem/reward: parallel ladder?
   removes a limitation or imposes a dependency? scales indefinitely? weakens
   crew composition? bypasses fuel/space/risk/time/mood/scarcity? reducible to
   one authored exception? makes the ship more or less necessary?
4. **Mod count is not the constraint — the capability ceiling is.** A large
   cosmetic/flavor library is endorsed; only ceiling-raisers get scrutiny.
   Curation is by Cherry Picker surface-trimming, not uninstalling.

## The three pressures that force motion

- **The Empire** — the singular escalating military pursuer, orbital-first. Its
  detection timer forces exit from any open-sky tile **in under one growing
  season** [owner 2026-08-06]. The nightside and dark/covered tiles greatly EXTEND
  the orbital clock and never stop it — *the player can always buy time, never
  safety* [owner 2026-08-14] — and substitute their own dangers and scarcities
  [owner 2026-08-05].
- **The Hutt ledger** — economic/criminal pressure; they want the ship back and
  they want paying, which is very Hutt. Strongly negative but recoverable.
- **Ta'Baa's clock** — the theological pressure to move (`05_the_clan.md`).

## v1 start (ruled and built)

- **Delivery is a SAVEGAME**, committed to the repo; the scenario def
  `Flight of the Utinni` exists so the engine embeds its ScenParts + pawns into
  one save [owner 2026-08-14/18/19]. The freeze IS a savegame: map ported →
  factions/ideoligions correct at initiation → save; nothing short of that is
  "the frozen world" [owner 2026-08-22].
- **Fixed pawns, fixed ship, fixed map.** Six founders (xenotype `MandrakeJawa`,
  all male, robe+hood): **Nekko Vok** (Captain, 47, the succession clock),
  **Tobb Nkik** (Keeper of the Articles), **Griz Utinn** (the Hands, droid-theft
  arc), **Yeku** (First-Hatched, the only real gun, love-gate candidate),
  **Sekki Vosh** (the Long Pot — sixth founder, ruled in for food), **Wim
  Ateeka** (Twice-Kin — the love-gate's living precedent). Full specs:
  `worldbuilding/SCENARIO_SPEC.md`. The start is HARD and stays hard
  [owner 2026-08-15].
- **The ikee** (`AA_Eyeling` reskinned): the clan's walking eye, bonded to
  Yeku, findable in the wild. *The Utinni is named for the find, the ikee for
  the looking.*
- **The first flight comes within hours** [owner 2026-12-20], and the clan did not plan it: "No, the ship woke by itself" [owner 2026-12-26]:
  the alarm sounds, the founders take fuel from ship husks, fix wiring, launch.
  The second launch comes after repair, by the player's choice [owner 2026-10-10].
- **Strangers stay enabled** — a wanderer is not a free colonist, it is a
  SITUATION the clan's doctrine answers (enslave; love-gate if Jawa)
  [owner 2026-08-22].

Campaign version one grants no Force ability, including from the pale tree (owner, 2026-12-01).

## Victory [owner 2026-08-30]

v1 is OPEN-ENDED: the arcs provide climaxes, nothing rolls credits. The
pressure systems (pursuit cadence, the pride-crisis) give the late game its
shape. The authored endings are the ways to win: many, each one listed in
`design/truestore/ways_to_win.md`. The old hold that put them off to a second
version is lifted [owner 2026-12-23, 2026-12-24].

## Fuel is life

**Many paths to fuel, or the ship starves** [owner 2026-08-15]: helixien gas
(junker and wreck sites in the Poison Forest and the Rot [owner 2026-09-12]: "They are junker
related and happen in the poison forest and rot."), propane lakes (the deep night), tar pits (the
Pyrelands margin). They differ in ACCESS COST, never in viability; no quest or
faction may ever gate the last remaining path. Redundancy is the requirement.

## Names of record [owner 2026-08-15]

| thing | name |
|---|---|
| planet | **Ash'karr** — "The Sundered" |
| scenario | **Flight of the Utinni** |
| ship | **The Utinni** (born *Kolyska*, "Cradle") |
| burning savanna | **The Pyrelands** |
| the one mega-structure | **The Rust Cathedral** |
| the precursors | **Rakata** (endonym) / **the Forsaken, the Forgotten** (exonym) |

"The Sundered" must appear in player-facing text at least once (it does, in the
opening narration). `Ash'karr`'s apostrophe is the character most likely to be
silently stripped — check it everywhere a name is written.
