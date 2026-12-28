# The reviewer's check list

Each rule names what decides it: a program, or taste. Run the commands in the mod's folder. A command that prints nothing
found nothing; it did not prove the rule.

Enforcement: none, no hook or gate runs this list yet. The kit's own check program is one step of the plan in
`~/hansolo/concepts/MenuCraft/DESIGN.md` (the order of work).

## A program decides

**No Tiny font.** Red: any line that draws words or numbers.
```
grep -rnE 'GameFont\.Tiny|LabelFit\(' --include=*.cs .
```
**No English in the code.** Red: any line of a page that a player sees. Dev tools and tests may stay.
```
grep -rnE '(Label|CheckboxLabeled|ButtonText|SliderLabeled|TipRegion|TextEntryLabeled)[A-Za-z]*\([^;]*"[A-Z][a-z]+ [a-z]' --include=*.cs .
```
**A listing keeps to one column.** Red: a file is named.
```
grep -rl 'new Listing_Standard' --include=*.cs . | xargs -r grep -L maxOneColumn
```
**Textures load once.** Red: a file is named.
```
grep -rl 'ContentFinder<' --include=*.cs . | xargs -r grep -L StaticConstructorOnStartup
```
**Each Begin has its End in a finally.** Red: a Begin with no `finally` after it.
```
grep -rnE 'Begin(Group|ScrollView)\(|finally' --include=*.cs .
```
**No cryptic text.** Red: the program says so.
```
python3 ~/hansolo/harness/run_tools/game_text_check.py .
```
**Nothing throws.** Open the page in the game with 0, 1 and 30 rows. Then read the triage of the log
(`skills/rimworld-modding/SKILL.md` names the tool). Red: "Exception filling window", "Mouse position stack is not empty",
or an error on word wrap or anchor.

**No text is cut.** Only for a page whose labels go through a helper that measures (`patterns.md`). With dev mode on, walk
through every page at two interface scales. Red: a warning "CUT TEXT" in the log. A page without the helper is not checked by
this; look at it.

## Taste decides, on a picture at true size

A reader who did not build the menu decides these.

- **The first look:** hide the page after three seconds. Can the reader say what waits and what to click?
- Does the block that matters most stand first? Does each heading say what its block is, with no tooltip?
- Are there as many clicks as decisions? Do ten answers take ten clicks, with the mouse at rest?
- Does each symbol have its word? Ask the reader what each symbol means before you tell.
- Do two different facts use two different forms? Two rows of green bars side by side are read as one.
- Is there a second sign beside each colour?
- Does each button say what will happen? Is there one main button for each card?
- Do numbers agree between two places of the page: a count and its rows, a sum and its parts, a limit in the settings and
  what is shown?
- Are the left edges in line and the gaps alike? Is there air on all four sides?
- What does the page look like with nothing in it, with one row, with thirty?
- Does it look like RimWorld beside the bottom bar?

## In the game, by hand

- Interface scale 1, and the largest that the options offer on this screen: this is the narrow screen of 1024 x 768 units.
- Paused, and at full speed: motion runs alike.
- Click twice fast on an answer: one thing happens for each click, and to the row that stood there.
- Enter, Escape, the wheel at the list's end, a click outside.
- A pawn of the page dies or leaves while the page is open.
- Close and open: the same page, the same scroll, the same open row. Load another save: nothing of the old one is left.
