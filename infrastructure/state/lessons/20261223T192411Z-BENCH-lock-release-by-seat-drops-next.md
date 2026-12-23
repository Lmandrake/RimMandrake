A game-lock holder that releases by seat name can release another run's hold. On 2026-12-23 the FeverWood run's tools/restore.sh released Steve4 while the lander's own holder (seat BENCH) still waited for its RELEASE_NOW file; the next run (also seat BENCH) took the game at once, and the holder's later 'release Steve4 --seat BENCH' would have dropped that run's hold. After any other tool has released the game, end the holder process by its pid; never let it release by seat. Check the generation of the hold before a release.
item: NONE
home: NONE
