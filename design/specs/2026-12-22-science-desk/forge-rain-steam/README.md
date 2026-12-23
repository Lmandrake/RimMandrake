# Science desk: TheForge rain, scald, steam and drain (run TheForge-20261222T175824Z)

**Numbers that hold.**
- The scald at 2 per 90 ticks is 56 severity per game hour. A healthy adult is downed after about 1,900 ticks in the open, and a short burst hurts without killing, so bar 5 holds.
- The evaporation cap of 1.5 cm a day sits inside the physical range of 4-18 mm a day.
- Rain on open lava does flash to steam.
- A rain flood that drains in hours is right. The old "about 5 days" was wrong.

**What physics changes.** There are three changes, all offered and none required. The owner's ruling that first-guess numbers ship still binds.
- **How hot the rain lands.** A falling drop takes the air's wet-bulb temperature within seconds. In steam-laden Forge air at 57-71 °C, that puts the rain at about 55-70 °C. Water that hot burns soaked skin in 1 s to about 30 s, so the scald is real on a Forge tile. On the 4 °C and 20 °C test tiles it would not be. A scald that follows the air would cost bar 5 on the owner's walk save, which sits on a 4 °C tile. So the inbox proposes it only with a floor.
- **How long a downpour lasts.** One storm cell rains for 20-30 min. Only organised systems last "several hours or more". The 8 h single burst is the extreme case. A string of the pulse's own 20-40 min bursts would be more natural.
- **How fast ash soaks.** Fresh volcanic ash soaks 5-12 cm a day. The FlowWorks rate for ash, 1 cm a day, is 5-12 times too slow. That rate is a shared setting, so the Forge's own drain should stay. At the end, the measured drain ran at about 22 mm an hour, the rate of 20-year ash. A drain of 6-15 h would match fresh ash.

A steam front leaves fog and a film of 0.2-3 mm of water, not a puddle. Every number here carries its tag ([measured], [sourced] or [guess]) in the inbox file.

The full table, the sources (each fetched) and every number with its tag are in `for_TheForge_inbox.md`. The calculation is in `calc.py`, with its output in `calc_out.txt`.

**Unchecked.** The Forge's net sunshine and humidity are not written down anywhere, so they are guesses. No live game was run.
