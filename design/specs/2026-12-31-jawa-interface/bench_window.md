# The bench window: one large window for every work bench

Line: RIMMANDRAKE_REBUILD_THE_WORK_BENCH_WINDOW_FOR_EVERY_BENCH. Design Version: Jawa interface 0.4.0. Code: `src/RimUtinni/MenuShell/Source/Bench/`.
The picture that the user picked: `C_scope_bills.png` in `D:\ClaudeWork\rimmandrake\art\bench-window-2027-01-01\`.
The colours, pictures and frame come from the one skin (`one_skin.md`); this page is about the layout and what the window does.

The user, 1:32 AM PST Jan 1 2027: "Eager to see your reworked ui for many benches."

## What he sees

- The window opens where he opens the Bills tab of a bench. Its head has the name of the bench, who works there, or why nobody can (no power, no fuel, switched off, broken).
- The tabs are Bills, each tab that the bench has of its own (Storage), Power or Fuel, and Info.
- Each bill is a row: the picture of the thing made, its name, its rule in words, a bar, a lamp with words, minus and plus, Details, remove.
- The settings of the chosen bill stand at the right, in the same window.
- Below stand the bright key Add a bill, Paste, the count of the bills, and Close.
- A patient's operations, and a tab of another mod that shows the game's list, get the same rows in a small form in their own place.

## ACCEPTS

- A bench is a `Building_WorkTable` that the player selected alone, whose bills tab is `ITab_Bills` or a child that does not draw itself.
- The small list takes each caller of `BillStack.DoListing`.

## PROMISES

- **no-bench-by-name**: the window asks what a bench has; the source holds no name of a bench. Test: `selftest_bench_window.py`.
- **stands-on-the-screen**: with its housing and wires, at each interface scale that the game offers. Tests: `tests_bench` (`Place`, `Inside`); `prove_bench_window.py --do scales`.
- **each-act-of-the-game**: order by drag and by arrows, repeat modes, number, pause when satisfied, filter, search distance, skill range, chosen worker, where the product goes, copy, paste, rename, suspend, remove. Test: `prove_bench_window.py --do acts`, a real click for each, read from the fields of the bill.
- **recipes-from-the-game**: Add a bill shows the game's own list, after each other mod has changed it. Below it stands what the bench makes later, with the reason. Research that the game hides stays hidden.
- **other-mods-stay**: what another mod draws beside the list, on a row or in the bill dialog still appears and works (§Other mods).
- **steps-back**: the game's window comes at once when the switch is off, when a tab draws itself, when another mod takes the list away, and after three faults in one session.
- **words-from-the-language-file**, **colours-from-the-one-skin**. Test: `selftest_bench_window.py`.
- **cheap**: the bills are read four times a second, not at each frame, and only rows on the screen are drawn. Test: `prove_bench_window.py --do many`.
- **nothing-in-the-save**: the window writes only what the game's own window writes.

## DOES NOT SURVIVE

- A mod that draws into the small bills tab at a place outside its upper right corner: its drawing is not seen. The switch gives the game's tab back.
- A mod that rewrites the code of the game's bill dialog (a transpiler): its change shows only in the game's own dialog, which the key "The game's own window..." opens.
- What a count began with is not in the game's data. After a load, the bar of a counted bill starts again at what is left.

## LIMITS

- Three faults, then the game's window for the rest of the session. Danger: a fault at each frame fills the log and leaves him without bills. Evidence: 2027-01-01, a grid with unlimited power overflowed a number on the Power tab: three faults in one second, then the game's window came and the bills could be used. The number is repaired (`BenchRules.Whole`).
- Fifteen bills is the game's own limit. It is lifted when another mod has lifted it in the game's list.

## Other mods (the full list of 614, read from their code on 2027-01-01)

Run live in one game with ours, each act by a real click: Better Workbench Management, Dubs Mint Menus, Research Reinvented, FlowWorks. The others are read, not run.

| mod | what it does to the bill window | in ours |
|---|---|---|
| Better Workbench Management | copy all, paste all, link; keys on a row; drag; its own dialog parts | its keys stand beside Close and under "From other mods"; the drag is ours; its dialog opens by a key. It empties the game's clipboard after a copy: our Paste remembers the bill |
| Dubs Mint Menus | a second list of recipes beside the bills | left out: Add a bill does this. Its list stays in the game's tab |
| Research Reinvented | adds prototypes to the recipes | they stand in Add a bill |
| Prison Labor, Tabula Rasa | more choices of who may work | they stand in the menu of "Who makes it" |
| What's Missing? | words in the game's bill dialog | seen in the game's own dialog; ours says what is missing in Add a bill |
| GravTide | its own dialog for one bench | its own part stands in the panel; the dialog opens by a key |
| FlowWorks (ours) | a style key in the bill dialog | seen in the game's own dialog, by a key |
| Rimefeller | its console draws its own tab | ours steps back |
