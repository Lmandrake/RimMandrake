# Miasma's tide: what drives the surge, and how fast it walks in

**Answer.** Ashkarr has no moon and no eccentric orbit, so there is no tide. The sea can still come in: wind piles
it up against the shore (wind setup), and a low-pressure front lifts it. An onshore wind of about 8 m/s, held for
hours over a shelf about 10 m deep with 200 to 500 km of water upwind, lifts the coast 0.4 to 1.0 m. That covers the
run's 0.34 to 0.68 m peaks. On flat delta ground a real flood front moves at about 0.01 to 0.14 cells a tick, because the slow rise of the
water limits it [guess ~60 %: rise over slope, not scripted]. Manning sheet flow allows 0.009 to 0.79 cells a tick
[computed]. The run's cap of 10 squares a tick is 0.025 to 0.2 cells a tick on a front 50 to 400 squares wide, so it
sits inside the Manning range. Keep it. Two numbers are wrong by physics:
- **Pools should drop about 1.2 cm a day, not 4.5 cm.**
- **The surge should lose about 0.10 m between the shore and the fresh edge, not 0.40 m.**

**The premise, as evidence.** Only 12 of the 93 Miasma tiles lie within one tile (about 200 km) of a sea. The median
distance is 2,236 km. On the other 81 tiles no sea surge can reach the map. There, "the sea" has to be a brine lagoon
or pan too small for the world map, or a river flood. The owner's ruling stands: the surge is core, and "the sea
walks in and goes home". The inbox file gives a version that keeps it.

**What could drive a surge here**
- **Wind setup** (the main driver), Δh = sqrt(2κu²F cosφ/g + h²) − h with κ = 3.3e-6
  [sourced: https://en.wikipedia.org/wiki/Wind_setup].
  - The Miasma's tile-mean winds are 1.8 to 6.7 m/s, median 3.3 [planet wind model]. Those winds give a few cm to
    0.3 m.
  - A 0.5 m surge needs a spell of 8 m/s or more onshore. On the coasts that comes from the "fresh" band (5.5 to
    10.8 m/s): at most 10 % of the time on the 12 coastal tiles, and at most 29 % on the sea within 800 km. The
    Stormwall's strong winds (strong share up to 0.29) blow over Grey Sea far from the Miasma; the nearby sea has a
    strong share of 0.0005 or less [model]. So a surge is a fresh-wind spell, an event, which fits "no timer gives
    it away".
  - A 20 km lagoon 1 m deep gives 0.22 m at 8 m/s and 0.48 m at 12 m/s (the lake form, Δh = 0.5κu²F/(gh), same
    page; my calculation). So inland the same physics reaches the low peaks; the top 0.68 m needs a stronger wind,
    a longer lagoon or a pressure low on top.
- **Low pressure** adds about 1 cm per hPa [sourced: https://en.wikipedia.org/wiki/Storm_surge]. A Stormwall low of
  10 to 30 hPa adds 0.1 to 0.3 m [guess ~50%].
- **Seiche** has period T = 2L/sqrt(gh) (Merian) [sourced: https://en.wikipedia.org/wiki/Seiche].
  - The whole Grey Sea (about 3,700 km across if the planet is Earth-sized) sloshes once in 3 to 9 days at depths
    of 100 to 10 m. So one storm can bring a smaller second surge days later.
  - A 20 to 50 km bay or lagoon sloshes in 3.5 to 9 h, which matches the run's 4 to 8 h rise.
- **Libration tides: none.** The world definition never mentions eccentricity, libration or a moon.
- **Rain or meltwater: none at the coast.** Rain falls only high up on the dayside, and the median Miasma tile gets
  0 mm. 32 tiles have a river, so a river flood pulse is possible there. It would come from the fresh edge, not the
  sea.
- **A bore** (a front at sqrt(gh): 0.7 to 2.1 cells a tick) needs a big tide in a funnel
  [sourced: https://en.wikipedia.org/wiki/Tidal_bore]. Ashkarr has no such tide.

**Pools.** I ran Penman for open water over 729 cases: sun height for the tile, haze, 26 to 51 °C, 60 to 95 % humidity,
winds from the wind model, and brine. Evaporation came out at 1.0 to 30.5 mm a day, median 9.9. The tiles run to
59.1 °C (median 42.8); at 59 °C the top case is 31.9 mm a day, and at 42.8 °C the central case is 12.5. **No case reached
the run's 45 mm** [sourced: https://en.wikipedia.org/wiki/Penman_equation,
https://www.fao.org/4/x0490e/x0490e07.htm]. In the delta's wet mud, little water seeps down into the ground
[guess ~60%].

**Unchecked**
- The cell size: 1.5 m is an ASSUMPTION; the game files do not give one.
- The depths of the Grey and Twilight Seas: not defined; I assumed 10 to 30 m.
- The haze and the humidity: not in the tile data.
- The pressure drop of a Stormwall low.
- The width of the surge front, and the real slope of a live map.

The scripts are in `/Users/mandrake/ClaudeWork/scratch/sdm_calc/`. The details and the numbers to change are in
`for_Miasma_inbox.md`.
