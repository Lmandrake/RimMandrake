# Landing the painted faces: what is merged, what was chosen, how to land it

The branch `faces-ready-to-land` holds Living Faces 0.1.29, Star Wars Races 1.0.7 and Jawa Rules 1.3.6, merged by source onto main as
main stood on December 31, 2026. Nothing of it is on main. It lands when the user passes the faces at his walk; that pass is his act.
Line: `RIMMANDRAKE_PREPARE_THE_FACES_MERGE_BEFORE_HE_PASSES_IT`.

## What lands

| mod | folder | from | on main before |
|---|---|---|---|
| Living Faces 0.1.29 | `src/RimMandrake/Faces` | HanSolo run `Faces-20261223T230420Z` | nothing: a new mod |
| Star Wars Races 1.0.7 | `src/RimStarWars/StarWarsRaces` | the same run | an older one, with work of its own |
| Jawa Rules 1.3.6 | `src/RimStarWars/JawaRules` | HanSolo run `JawaPeople-20261228T101009Z` | an older one, with one change of its own |

Droidworks is not in it. Its builder rewrites it as 0.2.0. One file of the Jawa people run belongs there (`DroidSecondHands.cs`, with its
line in `Droidworks.csproj`); the letter is in the inbox of the Droidworks run. Without that file a free droid does not help a Jawa carry
a load for two, and nothing else is missing. The two mods can land in any order.

## Each conflict, and what was chosen

### Star Wars Races

- **Defs, texts, icons, `MayRequire`:** the run had taken main in up to December 30, so its files are main's plus its own work. The run's
  were taken wherever both had a file.
- **The forsaken sleeper** (`RSW_ForsakenLord.xml`, `RSW_ForsakenSleeperCasket.xml`, `RSW_ForsakenSleeper.cs` with its `Compile` line): only
  main has it. Kept.
- **`selftest_head_shapes.py`:** main's is newer. Kept.
- **`Patches/RSW_RakatanStalksBehind.xml`:** main's stand-in until Faces drew the stalks behind the clothes. Faces 0.1.29 does that itself
  for child, youth and grown (layer 52). Deleted.
- **The three Ortolan heads:** main's are kept, not the run's. The user kept main's pictures by name; the run took the black line off
  them, and his question 13 (Ortolan) is open. The run's three pictures lie in the art store. See "His to say" below.
- **The Gand and the Chadra-Fan:** the run's new texts had dropped the sentence that says why they are small and short-lived. The user
  asked for that explanation in the description (card, October 18), so it stands again behind the run's text.
- **The generator** (`gen_races_mod.py`) wrote the old texts, so its next run would have undone 144 of the run's texts, signs and values.
  They now lie in `src/RimMandrake/Utils/gen_races_own.json`, and the generator gives back the committed files exactly.
- No picture and no `texPath` that only main held is lost (compared by a script, file by file).

### Jawa Rules

- **The brown stand-in hood** (main's only change since the run's copy): dropped. The new kit draws the whole Jawa, hood included.
- **What that hood left behind** went too: `Patch_JawaHoodSwimming.cs`, `PawnRenderNodeWorker_JawaHoodFallback.cs`, `RSW_HoodKernel` with its
  tests. Nothing called them. The Jawa people run is asked to make the same removals in its own copy.

### Tools that read these mods

- `src/big_mods.json` names the folder `RimMandrake/Faces` (it said `RimMandrake/LivingFaces`).
- `Utils/clothes/hats.py` and `Utils/clothes/hair_under_hats.py` read the painted heads from `src/`, not from the run's folder.
- `Utils/lint_jawarules_defs.py` reads the new kit. It also goes red when Jawa Rules ships a picture at a path of the Armoury.
- `Utils/art/land_run_art.py` asks git once for all pictures; before, 38,772 pictures would have taken over four hours of git calls alone.

## Does Painted Clothes now replace what Faces still carries?

| thing | answer |
|---|---|
| The HatHair node of Faces | Stays. It serves a player who has Faces and not Painted Clothes. With both, Painted Clothes switches it off itself (`RM_HairUnderHat.cs`, `BeforeFacesHas`). Nothing to mend. |
| The Jawa hood picture that lay over the Armoury's | Faces 0.1.29 had already moved its copy to `RM_Faces/People/Jawa/Worn/`, for Jawas only. Jawa Rules still shipped four pictures at `SWApparel/Robes/jawa/hood*`, with the same bytes as the Armoury's and named by nothing. Mended here: deleted. |
| `RSW_RakatanStalksBehind.xml` | Replaced by Faces 0.1.29 itself. Mended here: deleted from Star Wars Races. |

## What was tested

- **Build:** the three DLLs build with no warning and no error, and their source stamps fit.
- **Tests:** the 41 self-tests that name one of these mods pass with the pictures present. Six of them need a python with `scipy`
  (`/home/mandrake/.venvs/rw3d/bin/python <test>`); the system python has none. `selftest_faces_logic.py`: 16.9 million checks, 0 failures.
  Jawa Rules: the fuzz passes, and its 24 planted faults are all caught.
  Red on main too, and not from this merge: `selftest_paint_list.py`, `selftest_night_horrors.py`, `selftest_utinnipatches_dump.py`.
- **One load, one play:** NomadH6 (headless), 30 mods: the three with Painted Clothes, Garments, the Armoury, main's Droidworks and their
  dependencies. It loads. In a quick test colony 72 calls spawned three people each: every one of the 69 species kinds of Star Wars Races,
  and the game's colonist. 3,000 ticks ran: no error and no exception. The only red lines are seven of Droidworks, whose research names a
  tab of the campaign mod, which was not in the list. One yellow line is ours: "JawaKitMemory probably needs a StaticConstructorOnStartup
  attribute". Two mods on main get the same line.
- After that load the branch changed three things without a new load: the settings list of Faces keeps to one column, two descriptions
  (Gand, Chadra-Fan), and the three Ortolan heads went back to main's.
- **The landing** was rehearsed in a scratch clone up to the publish: the squash has no conflict, the art guard finds 0 pictures without an
  event, the DLL stamps fit.

## Not proved

- **No picture was looked at for this merge.** The headless game draws nothing. The walk is the look.
- **No fresh reader has read the changed code yet.** The reader reads landed commits only; the call stands in the landing commands.
- **`./publish` with this many pictures.** The landing below was rehearsed up to the publish, not through it.
- **Mod Settings, saving and loading** were not tried on the merged set. The runs tried them on their own sets.
- **Droidworks 0.2.0 beside these mods.** It does not exist yet. Main's Droidworks was in the load.
- **The Star Wars peoples lie in a general mod.** `Faces` has the prefix `RM_` and holds the painted heads and bodies of the Star Wars peoples.
  The consolidation plan gives a big mod one tier, and names `RimStarWars/StarWarsFaces` for them. Splitting them off changes no look, but the
  paths and def names of some 30,000 pictures. It must be done before the world save is made; it need not hold up this landing.

## His to say

1. **The faces:** pass or not, at the walk.
2. **The Ortolan's black line** (question 13 of the Faces run). At the walk he sees the run's heads, without the line. This branch has the
   heads he kept, with it. If he says yes to the new ones, run this on the landing branch, with his own words:

```
for v in "east 0f68f5982fe9700e4397cd60bfd1740289522f79e0af750d6d1c6f11abade5b8" \
         "north 33a85386a394ca03b0de2b425d29088db7801afc43c7e48a1ee7634f25bfdd4c" \
         "south df8177eb42890c6e5c7f5fe418d39f74ecdbe0eae2e708e5766845930c959d85"; do set -- $v
  python3 src/RimMandrake/Utils/art/art.py install StarWarsRaces RimMandrakeSW/Heads/Ortolan/Ortolan_Head_$1.png $2 \
    --reason script:src/RimMandrake/Utils/art/land_run_art.py --replace-owner-said "<his words>"
done
```

## When a run has a newer version

The Jawa people run works on 1.3.7: review 006 (seven findings) and three things the user asked for on December 31 (the brown band in a hood,
the trait card, the load that hides its carrier). It was not finished when this branch was made. If he passes the faces before it is done,
land 1.3.6; 1.3.7 lands alone later. To take a newer version onto the branch, for each of the three mods that changed:

```
# Jawa Rules: only what the run changed after 1.3.6, laid over the branch
B=$(git rev-parse HEAD); R=runs/JawaPeople-20261228T101009Z/mod/JawaRules; M=src/RimStarWars/JawaRules
git -C ~/hansolo diff --binary --full-index f3be515289 HEAD -- $R ":!$R/Assemblies" ":!$R/Source/Kernel" ":!$R/Source/SelfTest" \
  ":!$R/Textures/SWApparel/Robes/jawa/hood*" ':!*/obj/*' ':!*/bin/*' > /tmp/new.patch
git apply -p5 --directory=$M /tmp/new.patch
cp ~/hansolo/$R/Source/Kernel/*.cs $M/Source/Kernel/; cp ~/hansolo/$R/Source/SelfTest/*.cs* $M/Source/SelfTest/
python3 src/RimMandrake/Utils/winbuild.py JawaRules
RIMFLOW_SEAT=HANSOLO python3 src/RimMandrake/Utils/art/land_run_art.py --base $B --apply src/RimStarWars/JawaRules
```

`--base` is the branch as it was before the copy, never `origin/main`: the art ledger of the branch already holds the first version's pictures.

For Faces and Star Wars Races the same, with `R=runs/Faces-20261223T230420Z/mod/<mod>` and the base `6f240c008e` (the released 0.1.29) in place
of `f3be515289`. Leave out `Assemblies`, and of Faces also `Source/Tests` (the two files there run in this repo now). **That folder is in the
middle of 0.1.30 since December 31, 11 AM: take nothing from it before its `DONE`.** After Star Wars Races, run
`selftest_gen_races_mod.py`: a new text in a generated file must also go into `gen_races_own.json`.

Checked on December 31 at 2 PM with `git apply --check`: what the Jawa people run had changed so far goes on without a conflict, and so do
the texts and code of Faces. The Jawa people run had already made the removals that it was asked for, so its own Kernel and SelfTest files
can be taken whole.

## The commands that land it

About 38,900 pictures, 425 MB. In a scratch clone; each block is one call.

```
python3 src/RimMandrake/Utils/scratch_clone.py clone "land the painted faces" --slim --fetch     # then cd into the folder it prints
git fetch origin main faces-ready-to-land:refs/remotes/origin/faces-ready-to-land
git checkout -B faces-landing origin/faces-ready-to-land       # first the branch, or the next line finds no folder of Faces to fill
python3 src/RimMandrake/Utils/scratch_clone.py shape . --media src/RimMandrake/Faces src/RimStarWars/StarWarsRaces src/RimStarWars/JawaRules src/RimStarWars/Armoury
git checkout -B faces-landing origin/main
git merge --squash origin/faces-ready-to-land                  # a conflict: decide it by the rules above
```

```
python3 src/RimMandrake/Utils/winbuild.py Faces; python3 src/RimMandrake/Utils/winbuild.py StarWarsRaces; python3 src/RimMandrake/Utils/winbuild.py JawaRules
python3 src/RimMandrake/Faces/selftest_faces_logic.py
python3 src/RimMandrake/Utils/selftest_gen_races_mod.py
python3 src/RimMandrake/Utils/selftest_lint_jawarules_defs.py; python3 src/RimMandrake/Utils/selftest_jawarules_fuzz.py
```

```
# first, in src/big_mods.json, give each of the three parts its walk, as Pyrelands has it:
#   "walk": {"run": "Faces", "verdict": "<stamp of the verdict>", "build": "0.1.29"}
python3 src/RimMandrake/Utils/big_mods.py check
./publish -m "Living Faces, Star Wars Races and Jawa Rules land: he passed the walk" -m "<his words, whole>" \
  src/RimMandrake/Faces src/RimStarWars/StarWarsRaces src/RimStarWars/JawaRules src/big_mods.json \
  src/RimMandrake/Utils src/RimMandrake/rimflow infrastructure/state/art/events/HANSOLO.jsonl infrastructure/state/lessons design/RimMandrake/faces_landing.md
git merge-base --is-ancestor <the sha that it prints> origin/main && echo LANDED
```

The push of the pictures took two minutes. `./publish` runs on when its terminal closes; the same command again finds it.

Then the one fresh read of the code that was changed for this merge. It could not run before: the reader reads landed commits only. Give the
call a limit of an hour.

```
python3 src/RimMandrake/rimflow/fresh_reader.py read --wait --fix <the landed sha> $(printf 'src/RimMandrake/%s ' Utils/art/{artledger,land_run_art,retire_orphan_art,selftest_land_run_art,selftest_retire_orphan_art}.py \
  Utils/clothes/{hats,hair_under_hats}.py Utils/{gen_races_mod,lint_jawarules_defs,mutate_jawarules_fuzz}.py Faces/selftest_faces_logic.py rimflow/{fresh_reader,fresh_read_beside,selftest_fresh_reader}.py)
```

Then deploy each of the three to the game he plays: `python3 src/RimMandrake/Utils/deploy_custom_mods.py --mod Faces` (plan), then with
`--apply`; the same for `StarWarsRaces` and `JawaRules`. The first copy of Faces to a game took over half an hour (measured on NomadH6).
Any test list of a mod that shows people needs `mandrake.rm.faces` from then on.
