# BOUNDARY: the buttons of a walk station, Design Version 0.2.0

Line: `RIMMANDRAKE_WALK_STATIONS_CARRY_BUTTONS_TO_START_AND_TO_RESET`, written 2027-01-01.

The danger: at a station the user had to search the debug menu for the action that starts it, and nothing put the station back for a second look.

Code: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchStationButtonsCore.cs`, `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchStationButtons.cs` and `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchStationReset.cs`.
The sign that carries them is `JawaBenchReviewLabels.cs`; the plan form and its check live in the HanSolo repository (`harness/walk.py`,
`SOLOWALK.md` §The buttons of a station).
Offline tests: `selftest_station_buttons.py`. Live: `prove_station_buttons.py`.

## ACCEPTS

- **one-more-field-on-the-line-of-a-sign.** `[@x,z;]label~step~step;label~step`; a step is `action:CATEGORY/NAME[@x,z]`, `press:LABEL@x,z`,
  `setting:TYPE.FIELD=VALUE` or `reset:x1,z1,x2,z2`. An older companion ignores the field and draws the sign.
- **a-caller-that-holds-the-game.** A button changes a live game.

## DOES NOT SURVIVE (not promised)

- **what-a-mod-keeps-in-its-own-memory.** The phase of a storm, a list of lost goods. The mod's own "end it" action goes into the reset button. A thing
  that a mod holds in such a list is copied, and the message of the reset says so.
- **what-stands-outside-the-ground-of-the-station.** Its own goods and people are fetched back from there; what belongs to another station stays.
- **letters-relations-research-and-the-clock.** Also visitors, group orders, goods merged into another stack, a body that the game has discarded.

## PROMISES

- **a-wrong-button-is-refused-when-the-sign-is-placed.** A name that no loaded mod has, a button without a step, a place off the map: the one who
  places the sign hears it, never the user by a click. The sign stands either way.
- **a-station-is-known-by-the-number-on-its-sign.** As the posts read it, so ">> S1 (question 1): ..." is S1.
- **a-click-on-the-sign-shows-the-commands.** At the bottom of the screen, as the commands of a selected thing; a chosen order, a debug tool or a
  window over the sign keeps its click.
- **an-action-gets-the-place-of-its-button.** For that one call the game believes that the mouse is there, and never after it.
- **a-press-does-what-the-button-of-the-thing-does.** `press` finds the button with these words on a thing that stands on the cell, and presses it. A
  button that is off says why and is not pressed.
- **reset-brings-back-the-thing-itself.** Things, people (the dead too), floor, roofs, sand, snow, fire, weather and the settings of this station,
  as they stood when the sign was first read or placed in this game.
- **reset-takes-away-only-what-came-since.** What another station or the map brought is not touched.
- **no-setting-is-written-to-his-settings-file.**
- **the-buttons-come-back-with-the-save.** On every map of a tour.

## Live reading

Steve4, 2027-01-01, 10:24 to 10:50 AM PST, on a copy of MD_walk_112: `prove_station_buttons.py` all PASS, the mouse clicks with them. The buttons of
the Windswept stations S1, S2, S4, S5, S8 and S9 were each pressed: the dust devil rose, the haboob came, the wooden hut fell, the goods blew away;
each reset put its ground back (S1: 72 of 72 things, S4: 82 of 82, S5: 87 of 87). Known there: Windswept's "end the dust devils" lets a devil thin
out for some seconds, and it takes up goods again after the reset; the mod's run has the repair.
