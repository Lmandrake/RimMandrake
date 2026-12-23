A Harmony prefix that takes `object[] __args` and also sets a `ref` argument loses the ref write: Harmony copies the array back over the arguments after the prefix, so the change never reaches the patched method, with no error and with the prefix's own counters going up. TheSump 0.1.2 (2026-12-23, live): the crust detour set `ref customizer` on PathFinder.CreateRequest and read the target through __args; every walk still went over the crust. Take the other argument by its real name (`LocalTargetInfo target`) instead.
item: NONE
home: rimworld-modding
