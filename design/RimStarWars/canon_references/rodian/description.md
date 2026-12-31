# Rodian

**defName**: `RSW_RimMandrakeRodian` (`src/RimStarWars/StarWarsRaces/Defs/XenotypeDefs/RimMandrakeXenotypes.xml`).
Assigned `Jawa_HuttCartel: S`, `Jawa_Junkers: S`, `Pirate: R`.

## Sourced text (Wookieepedia)
Rodians are a species of **reptilian humanoids**. Infobox: **height 1.75 meters**;
origin Rodia; habitat swamps; language Rodian. Skin color blue, green, orange,
red, turquoise, yellow; eye color blue, black, green, purple, red. Distinctions:
large and round pupil-less eyes, snouts, pointed ears, antennae, scaled and
usually green skin.

**Unusual abilities — this species is unusually well specified and the abilities
are all sensory.**
- 🔑 **Large pupil-less eyes that could see in the infrared spectrum.** The
  Pantoran Kevmo Zink suspected Rodians and his own people saw different spectra of
  light but was not sure where the divide lay (so the article marks the exact
  boundary as in-universe uncertain — do not sharpen it).
- 🔑 **Twin saucer-like antennae that detected vibrations and twitched atop their
  head.** Vibration sense, distinct from hearing.
- 🔑 **Suction cups.** The Rodian hand featured **five long, dexterous fingers with
  suction cups at the ends**; the pads helped them cope with swamp conditions and
  could be used to climb aquatic vegetation. **Their toes were a lot like their
  fingers: long and tipped by suction cups.**
- 🔑 **Could breathe air saturated with Clouzon-36 without a respirator**, despite
  being oxygen breathers.
- **The hand shape is asymmetric with human ergonomics**: an object designed for a
  Rodian would be uncomfortable for a human to use.

**Appearance.** Slender snouts (said to resemble those of **tapirs**), pointed
ears, and **a ridge of spines cresting their skulls**. Green — but sometimes red,
yellow or turquoise — scales covered their bodies, and their skin had a **rough,
pebbly texture, except on the snout and hands**. They were **cold blooded and had
green blood**. Rodians were **susceptible to vitiligo**. Females were physically
distinguished by their mammary glands, and some — like Greeata Jendowanian — were
capable of growing long tresses. **Rodians smelled rank to humans.**

## Visual brief
**Owner ruling 2026-10-08 (verbatim): "That's realistic, not these cartoon versions you keep using. Replace the canon with something more realistic. The web is full of them."** Deleted: the stylised Alien Archive print (`wookieepedia_alien_archive_illustration.jpg`) and the *Clone Wars* mother-and-child (`wookieepedia_female_and_child.jpg`). Added live-action: a Rodian child (*Book of Boba Fett*), a New Republic Rodian officer and a Rodian civilian (*The Mandalorian* S3), and a behind-the-scenes photo of the original Greedo mask. The Battlefront II render (`infobox_fullbody`) stays as the full-body gear reference.

🔴 **The live-action heads overturn two of this entry's old corrections — trust them:**
- **Eyes are GLOSSY BLACK (or very dark violet) hemispherical domes**, wet and reflective with hard specular highlights, set wide and bulging past the skull. Every live-action head (`child_bobf`, `officer_mando`, `greedo_unmasked`) is black; the civilian (`scam_victim_mando`) is dark plum-violet. The old brief's "pale iridescent lavender-white" came from the game render and the deleted illustration — **it is the game's look, not the screen's.** Draw dark glossy eyes.
- **The antennae ARE prominent: two stalked, cupped SAUCER-DISH antennae on top of the head**, angled up and outward, often tinted yellow-ochre against the green (`officer_mando`, `child_bobf`). The crest of small fleshy spines runs between and behind them (`scam_victim_mando`, `officer_mando`). The old "two blunt nubs at the temples" was wrong for live action.
- **Snout:** a tapering conical muzzle ending in a small puckered, pursed-lipped mouth; smoother than the head but with fine wrinkles.
- **Skin:** green — from olive and sage to blue-green — **densely pebbled and ridged across the whole cranium** like reptile/toad skin, finer on the snout. Ears and antennae may go yellow-ochre.
- **Ears:** pointed, swept back, at the sides of the head below the antennae; clearly visible.
- **Hands:** long green fingers with suction-cup tips (`child_bobf`).
- **Clothing:** ordinary galactic dress — uniforms, bright layered civilian robes, field gear. No species costume.

**donor_current_sprite.png is partial evidence, and the composite is better than
the file.** The copied file is
`SWX/Pawn/HeadType/rodian/Male_Rodian_south.png` — a **greyscale mask**, which is
correct for a RimWorld humanlike head (the game tints it from the skin-colour
gene, so its lack of colour is not a defect; the hue findings above belong on the
gene). Its silhouette is a good match: a domed cranium tapering smoothly to a
blunt snout. What the base file lacks is the eyes — it carries only two ordinary
small dots. **In the shipped composite that is compensated for**: the Rodian
xenotype's gene list includes `RSW_Eyes_Big` (a
`HeadAttachments/bigeyes/bigeyes*` overlay), `RSW_Headbone_rodian` (verified to be
`HeadAttachments/rodian/rodian_*.png` — two small temple nubs, i.e. the antennae —
now TOO small against the live-action saucer-dish antennae), `Skin_Green` / `RSW_Skin_DarkGreen`, `Outland_ScaleSkin`,
`Outland_Blood_Green` and `DarkVision` — so large eyes, green scaled skin, green
blood and low-light vision are all already modelled. **What is NOT modelled by any
file on disk: the glossy black wet sheen of the eyes, the stalked saucer-dish antennae, the crest of dorsal
skull-spines, and the suction-cup digits.** (`HeadAttachments/rodian/mohawk_*.png`
exists and is a small tuft, but it is wired to `RSW_Hair_rodian`, a hair gene, not
to the head — it is not the bony crest.)

## Breadth
*Added 2026-12-26 on the owner's words: "Might want to do a brief web search for many Rhodian appearances just to get a breadth of possibilities?"* The 20 pictures are in `breadth/`, not in the entry folder, on purpose: the canon check reads the first four pictures of the entry folder as its models, and those stay the live-action heads. The `breadth/` pictures show **what may vary from one Rodian to the next**. The breadth pictures do not change the body plan in §Must show.

**Two findings against the text above:**
- 🔴 **Green is the most common skin colour, not the only one.** Two live-action Rodians are orange (`chussido_orange_scout_full`) and brick red (`prisoner_red_blue_mirror_eyes`), and the Wookieepedia infobox lists blue, green, orange, red, turquoise and yellow. A red, orange, ochre or slate-blue Rodian is canon. The §Must show colour line says green only; read it as the colour of the common Rodian until the Conductor widens it.
- 🔴 **The eyes are dark and wet, but not always flat black.** On film they are also blue-violet (Greedo), red-brown (Greeata), dark green (Ouannii) and smoke-blue (Wald). A bright sky turns the whole dome blue (the prisoner).

| what varies | the range | pictures that show it |
|---|---|---|
| Skin colour | Leaf green, teal, olive, mint, grey-green; burnt orange, brick red, ochre yellow; slate blue; purple with tan plates | `chussido_orange_scout_full`, `prisoner_red_blue_mirror_eyes`, `nik_conda_ochre_folded_crest`, `windfisher_blue_grey_red_coat`, `leuro_khian_purple` |
| Second colour | Almost all have one: the snout is paler or yellower than the crown. Strongest: red crown with a tan snout; blue head with a pale green snout tip; orange face with red bands | `aurelio_red_tan_goggles_up`, `windfisher_blue_grey_red_coat`, `chussido_orange_scout_full`, `garra_cream_face_quilted_hood` |
| Skin texture | Crown always of round raised stones or plates, snout always finer. The stones go from small pebbles to plates like cracked mud; brow folds in rows in some | `neiya_sun_mottled_star_eyes`, `leuro_khian_purple`, `wald_child_eyelids` |
| Eye colour | Black is common; also blue-violet, red-brown, dark green, smoke-blue, wine | `greedo_seated_suit_and_hands`, `greeata_woman_blonde_mane`, `ouannii_mint_woman_mauve_hair`, `wald_child_eyelids` |
| How the eye catches light | One small hard white glint high on the dome (most); two glints; a soft window shape; a field of tiny sparks; the sky as a blue mirror; small violet and cyan facets | `nik_conda_ochre_folded_crest`, `aurelio_red_tan_goggles_up`, `neiya_sun_mottled_star_eyes`, `prisoner_red_blue_mirror_eyes`, `customer_facet_eyes` |
| Eyelids | A thick fleshy ring stands round each eye at all times. Half closed: a skin-coloured lid comes down flat over the top of the dome and gives a tired or sly look. Closed: the dome stays, skin-coloured, with one curved seam below its middle | ring: `aurelio_red_tan_goggles_up`, `wald_child_eyelids`; half: `gork_half_closed_lids_comic`; closed: `zotti_expressions_closed_eyes` |
| Crest | Three long bare spines; a tight brush of short spines; thick soft tendrils; tendrils folded flat; a brush of real hair; a long mane; swept-back locks | `neiya_sun_mottled_star_eyes`, `garra_cream_face_quilted_hood`, `waka_red_tendril_crest`, `nik_conda_ochre_folded_crest`, `gedeek_teal_mohawk_eyepiece`, `greeata_woman_blonde_mane`, `ouannii_mint_woman_mauve_hair` |
| Women | The same head. Some have long hair in place of spines, painted lips and earrings; others, like Chussido and Neiya Sun, have no such mark at all | `greeata_woman_blonde_mane`, `ouannii_mint_woman_mauve_hair`, `chussido_orange_scout_full`, `neiya_sun_mottled_star_eyes` |
| Children | About half adult height, head very large for the body, eyes larger in the face, short crest, soft thick lids | `family_of_three_desert`, `wald_child_eyelids` |
| The old | Weak evidence, one small drawing: jowls sag, lids hang, spines grow long and ragged. Legends text says of the aged Wald that his antennae began to sag and grey patches came on his snout | `father_old_and_fat` |
| Hands | Long thin fingers; the film hands end in wide round pads; the hand has the skin colour of the head | `prisoner_red_blue_mirror_eyes`, `greedo_seated_suit_and_hands`, `windfisher_blue_grey_red_coat` |
| Clothes | Tight suit and vest; quilted tabard with tusks; denim work jacket; leather and quilted hood; knitted robe and sash; silk and jewels; plain desert shift with beads; torn prison overall | `greedo_seated_suit_and_hands`, `chussido_orange_scout_full`, `waka_red_tendril_crest`, `garra_cream_face_quilted_hood`, `dar_wac_knit_robe_full`, `ouannii_mint_woman_mauve_hair`, `family_of_three_desert` |

### Five looks that a painter can draw at 128 pixels

- **The teal gunman** (`greedo_seated_suit_and_hands`): Teal head, blue-violet black eyes with one white glint each, short stiff spines. Orange vest over a turquoise suit with a pale stripe down each arm. Two blocks of colour carry it: teal and orange.
- **The orange scout** (`chussido_orange_scout_full`): Burnt-orange face with a brick-red band across brow and eyes and a pale crown. A collar of long pale tusks. Dark quilted tabard, long brown cloak. The tusks are the mark that reads first.
- **The blue workman** (`windfisher_blue_grey_red_coat`): Slate-blue head and hands, pale green snout tip, black eyes with a broad soft shine, a low dark brush of spines. Dark red coat, dust-coloured neck wrap. Cool head on a warm body.
- **The rich woman** (`ouannii_mint_woman_mauve_hair`): Pale mint skin, thick white and mauve locks swept back over the crown, dark green eyes, gold earrings. Purple and midnight-blue silk with a gold collar. The only one with a soft outline to the head.
- **The tinkerer** (`gedeek_teal_mohawk_eyepiece`): Yellow-green snout under a grey-green crown, a tall messy brush of dark teal hair, round lenses strapped over the eyes. Patched blue-grey jacket with short sleeves over a tan shirt. The lenses hide the eyes, so the hair and snout must carry the face.

## Must show
*Rewritten 2026-10-09 to the canon_check leniency lesson (`Transient/canon_check_leniency_2026-10-09.md`): body plan, colour layout and a negative, each checkable on a 256px sprite. Grounded in the live-action heads the visual brief names (`officer_mando`, `child_bobf`, `scam_victim_mando`, `greedo_unmasked`) and the canon text (owner ruling 2026-10-08: "That's realistic, not these cartoon versions you keep using.").*
- [ ] BODY PLAN: slender humanoid; domed head tapering forward into a conical snout ending in a small puckered pursed-lipped mouth; pointed swept-back ears at the sides of the head below the antennae
- [ ] Two stalked, cupped saucer-dish antennae on top of the head, with a crest of small fleshy spines between and behind them
- [ ] Very large glossy BLACK (or very dark violet) hemispherical eyes, wet and reflective, bulging past the skull profile — the darkest element of the head
- [ ] COLOUR LAYOUT: green (olive to blue-green) skin as a rule; orange, brick red, ochre, slate blue and purple are canon too (§Breadth); the snout paler than the crown; skin densely pebbled and ridged over the cranium, finer and smoother on the snout; ears and antennae may go yellow-ochre against the green
- [ ] Long fingers with suction-cup tips; ordinary galactic clothing
- [ ] Realistic rendering: natural rubbery prosthetic-skin texture and lighting, no outlines, no cartoon shading
- [ ] NEGATIVE: not the game render's look (no pale lavender-white eyes, no two blunt temple nubs in place of saucer antennae), not a human with a tint

## Engine limits
none known — the glossy black eye sheen, the saucer-dish antennae, the dorsal spine crest, and the suction-cup digits are all missing art, not a pipeline limitation.

## Source URLs
- https://starwars.fandom.com/wiki/Rodian (Wookieepedia article; direct page HTML is
  Cloudflare-walled — wikitext pulled via
  `https://starwars.fandom.com/api.php?action=parse&page=Rodian&format=json&prop=wikitext`,
  67,886 chars, 2026-09-15)
- https://static.wikia.nocookie.net/starwars/images/d/d3/Rodian_DICE.png (File:Rodian_DICE.png, the infobox image → wookieepedia_infobox_fullbody.jpg)
- NOT fetched this pass: https://www.starwars.com/databank/rodians (official Databank).
- starwars.com Databank page https://www.starwars.com/databank/rodian (read 2026-12-26 for its pictures; one kept)
- Breadth pictures, 2026-12-26: found through the Wookieepedia API (`list=categorymembers`, `Category:Images of Rodians`); the address of each file stands beside it in §Candidate images.

## Candidate images
- `wookieepedia_officer_mando.jpg` — live-action, *The Mandalorian* ch. 21; New Republic Rodian officer, clearest adult head: black eyes, yellow saucer antennae, spine crest, pebbled green skin; file `Unidentified Rodian Officer MandoS3.png` — https://static.wikia.nocookie.net/starwars/images/d/d5/Unidentified_Rodian_Officer_MandoS3.png/revision/latest?cb=20230331152123
- `wookieepedia_scam_victim_mando.jpg` — live-action, *The Mandalorian* ch. 18; Rodian civilian in bright layered robes, dark violet eyes, blue-green skin; file `Rodian scam victim.png` — https://static.wikia.nocookie.net/starwars/images/a/ad/Rodian_scam_victim.png/revision/latest?cb=20230310012450
- `wookieepedia_child_bobf.jpg` — live-action, *The Book of Boba Fett* ch. 5; Rodian child close-up — juvenile head, saucer antennae, suction-tipped fingers; file `Rodian child BOBF.png` — https://static.wikia.nocookie.net/starwars/images/3/3f/Rodian_child_BOBF.png/revision/20220130192029
- `wookieepedia_greedo_unmasked.jpg` — behind-the-scenes photograph, *A New Hope*: the original Greedo mask being removed; head small in frame; file `GreedoUnmasked.jpg` — https://static.wikia.nocookie.net/starwars/images/8/8f/GreedoUnmasked.jpg/revision/latest?cb=20120615191722
- `wookieepedia_infobox_fullbody.jpg` — photoreal game render (*Battlefront II*), infobox file `Rodian DICE.png`: full-body Rodian in field gear. Its pale lavender eyes are the game's — the screen eyes are black — https://static.wikia.nocookie.net/starwars/images/d/d3/Rodian_DICE.png

Breadth pictures (variety only, never the model of the canon check):
- `breadth/wookieepedia_chussido_orange_scout_full.webp` — photo, *Solo*; Woman. Burnt-orange face, brick-red bands over brow and cheeks, pale peeling scales on the crown; tusk collar, quilted tabard, long cloak, wrapped boots; 625x1044; file `Chussido.png` — https://static.wikia.nocookie.net/starwars/images/1/18/Chussido.png/revision/latest?cb=20180922043638
- `breadth/starwarscom_prisoner_red_blue_mirror_eyes.jpg` — photo, *The Book of Boba Fett*; Brick-pink skin, eyes that throw back the blue sky, long thin fingers that end in wide suction pads, torn work overall; 1280x853; starwars.com — https://lumiere-a.akamaihd.net/v1/images/rodian-main_de29c78f.jpeg
- `breadth/wookieepedia_waka_red_tendril_crest.webp` — game render, *Star Wars Outlaws*; Deep red skin that fades to orange on the snout, a mop of thick dark red tendrils, worn blue work jacket; 570x779; file `Waka.png` — https://static.wikia.nocookie.net/starwars/images/4/45/Waka.png/revision/latest?cb=20240910182748
- `breadth/wookieepedia_nik_conda_ochre_folded_crest.webp` — game render, *Zero Company*; Mustard and ochre skin, soft crest folded forward and flat between the antennae, one hard white glint in each black eye; 748x962; file `NikConda-ZeroCompany.png` — https://static.wikia.nocookie.net/starwars/images/7/7c/NikConda-ZeroCompany.png/revision/latest?cb=20260922035629
- `breadth/wookieepedia_garra_cream_face_quilted_hood.webp` — game render, *Jedi: Survivor*; Pale grey-green crown, cream-yellow face, short thin spines, green quilted hood, knitted scarf; 1230x1590; file `Garra-JS.jpg` — https://static.wikia.nocookie.net/starwars/images/3/38/Garra-JS.jpg/revision/latest?cb=20230601153744
- `breadth/wookieepedia_greedo_seated_suit_and_hands.webp` — photo, *A New Hope*; The classic teal; blue-violet eyes; long bony hands; tight turquoise suit with a quilted stripe, orange suede vest; 1066x1514; file `GreedoChalmunsCantina-SWBC32.png` — https://static.wikia.nocookie.net/starwars/images/c/cc/GreedoChalmunsCantina-SWBC32.png/revision/latest?cb=20240102013852
- `breadth/wookieepedia_greeata_woman_blonde_mane.webp` — photo, *Return of the Jedi*; Bright leaf green; long blonde-orange mane from brow to back; painted dark red lips; red-brown eyes; gold earring and collar; 320x442; file `Greeata btm.jpg` — https://static.wikia.nocookie.net/starwars/images/6/6d/Greeata_btm.jpg/revision/latest?cb=20100303204152
- `breadth/wookieepedia_ouannii_mint_woman_mauve_hair.webp` — photo, Galactic Starcruiser; Pale mint skin; thick white and mauve locks swept back; dark green eyes; earrings, silk, a jewelled collar; 960x1280; file `OuanniCloseup-Polygon.png` — https://static.wikia.nocookie.net/starwars/images/6/68/OuanniCloseup-Polygon.png/revision/latest?cb=20220226202031
- `breadth/wookieepedia_gedeek_teal_mohawk_eyepiece.webp` — game render, *Star Wars Outlaws*; A short brush of real teal hair in place of spines; strapped-on magnifying lenses; layered patched work clothes; 744x842; file `GedeekObaz-Outlaws.png` — https://static.wikia.nocookie.net/starwars/images/2/2f/GedeekObaz-Outlaws.png/revision/latest?cb=20240910182445
- `breadth/wookieepedia_aurelio_red_tan_goggles_up.webp` — game render, *Zero Company*; Raw red pebbles round the eyes and a pale freckled tan snout; the best view of the thick fleshy ring round the eye; goggles pushed up; 1701x2114; file `Aurelio-ZeroCompany.png` — https://static.wikia.nocookie.net/starwars/images/7/7c/Aurelio-ZeroCompany.png/revision/latest?cb=20260901133514
- `breadth/wookieepedia_neiya_sun_mottled_star_eyes.webp` — game render, *Zero Company*; Dark green stones on the crown, grey-cream snout, only three long spines, black eyes with a field of tiny blue-white sparks; 736x880; file `NeiyaSun-ZeroCompany.png` — https://static.wikia.nocookie.net/starwars/images/8/8e/NeiyaSun-ZeroCompany.png/revision/latest?cb=20260921140738
- `breadth/wookieepedia_windfisher_blue_grey_red_coat.webp` — game render, *Star Wars Outlaws*; Slate-blue skin with a pale green snout tip, blue hands, dark red woven coat with stripes, dusty neck wrap; 988x1235; file `UnidentifiedWindfisher-DabahPowerStation-Outlaws.jpg` — https://static.wikia.nocookie.net/starwars/images/3/3c/UnidentifiedWindfisher-DabahPowerStation-Outlaws.jpg/revision/latest?cb=20250305002647
- `breadth/wookieepedia_leuro_khian_purple.webp` — game render, *The Old Republic* (Legends); Purple skin with tan plates like cracked mud, wine-purple eyes, heavy purple lips; 862x950; file `Leuro-Khian.png` — https://static.wikia.nocookie.net/starwars/images/1/12/Leuro-Khian.png/revision/latest?cb=20121120033608
- `breadth/wookieepedia_family_of_three_desert.webp` — photo, *The Phantom Menace*; Child about half the height of the adults, large head on a short round body; blue vest and overall; long pale shift with bead strings; 350x450; file `3rodians.jpg` — https://static.wikia.nocookie.net/starwars/images/a/ac/3rodians.jpg/revision/latest?cb=20070713194526
- `breadth/wookieepedia_wald_child_eyelids.webp` — photo, *The Phantom Menace*; Child. Blue-violet to olive mottled skin, smoke-blue eyes that are half see-through, thick soft lids, violet lips, coarse brown tunic; 480x640; file `WaldFull-SWE.png` — https://static.wikia.nocookie.net/starwars/images/b/bd/WaldFull-SWE.png/revision/latest?cb=20220910225309
- `breadth/wookieepedia_dar_wac_knit_robe_full.webp` — photo, *Revenge of the Sith*; Whole body in good clothes: ribbed knitted open robe with full sleeves, broad sash, dark speckled trousers, tall boots; 425x900; file `DarWac-SWCTP.png` — https://static.wikia.nocookie.net/starwars/images/4/46/DarWac-SWCTP.png/revision/latest?cb=20230908053151
- `breadth/wookieepedia_customer_facet_eyes.webp` — animation render, *Tales of the Underworld*; Eyes sunk in a heavy brow and covered in small violet and cyan facets; grey-olive skin with dark crown stripes; brown robe; 652x815; file `RodianCustomer.png` — https://static.wikia.nocookie.net/starwars/images/9/90/RodianCustomer.png/revision/latest?cb=20250504231703
- `breadth/wookieepedia_gork_half_closed_lids_comic.webp` — comic, *Star Wars Adventures* 10; For the lids only, not for style: flat skin-coloured upper lids cover the top half of the eyes; 472x568; file `Gork the Rodian.png` — https://static.wikia.nocookie.net/starwars/images/b/b9/Gork_the_Rodian.png/revision/latest?cb=20210623071750
- `breadth/wookieepedia_zotti_expressions_closed_eyes.webp` — design drawing, *Young Jedi Adventures*; For the lids only, not for style: the lower right head has both eyes shut. A shut eye is still a dome, skin-coloured, with one curved seam below its middle; 1920x896; file `ZottiExpressions-ChrisBlackstock.jpg` — https://static.wikia.nocookie.net/starwars/images/0/0b/ZottiExpressions-ChrisBlackstock.jpg/revision/latest?cb=20250306021718
- `breadth/wookieepedia_father_old_and_fat.webp` — drawing, *Labor Pains* (Legends); The only old Rodian picture found, 290 by 320 pixels: sagging jowls, bristles at the jaw, long ragged spines, heavy hooded lids; 290x320; file `FatRodian.jpg` — https://static.wikia.nocookie.net/starwars/images/9/9c/FatRodian.jpg/revision/latest?cb=20090326044921

## ruling
The user reviewed this people on 2026-12-31. His rulings stand in the two sections below, and above every picture that shows lids (Wald, Gork, Zotti) or coloured eyes. The eye is a plain glossy sphere with one fixed highlight: no pupil, no iris, no glance, no lid, no brow that cuts the sphere.

## The user's rulings of Dec 31 2026 (they stand above canon pictures that differ)

- "THEY DO NOT HAVE PUPILS NOR EYES THAT MOVE. Just black spheres", and they have no lids. Some canon pictures show lids (Wald, Gork) or blue eyes; the eyes never move, never blink and never shut.
- "The mouth of the Rhodian should duplicate the rubbery snout look, that's very important." His four pictures: `owner_snout_pink_blue_eyes.png`, `owner_snout_family_of_three_live.png`, `owner_snout_green_mask_front.png`, `owner_snout_pale_front.png`.
- What the four pictures show: the face below the eyes narrows into one long, soft, rubbery snout; the mouth is a small puckered opening at its very tip, with thick soft lips that push forward; fine wrinkles run round the snout; no human lips, no teeth, no jaw line, no chin.

## Rodian Animation: Must-Haves (the user sent this list, Dec 31 2026, 11:22 AM PST)

- Eyes: Huge, glossy, bulbous, black-purple, pupil-less, no visible whites.
- Skin: Green-turquoise, leathery, densely pebbled reptilian scales.
- Snout: Elongated, tapering, tapir-like, ending in small, thick, puckered lips.
- Speech: Rhythmic fish-like puckering, opening and closing, subtle extension and retraction, elastic deformation synchronized to syllables.
- Mouth constraints: Minimal jaw movement, no human smiles, lateral lip stretching or visible teeth.
- Antennae: Two independently mobile stalks with flattened oval tips.
- Ears: Large, pointed, outward-facing, subtly twitching.
- Skull: Domed forehead, pronounced brow ridges, central crest of short spines, negligible chin.
- Expression: Convey emotion through antennae, head tilts, snout movement and quick, birdlike gestures.
