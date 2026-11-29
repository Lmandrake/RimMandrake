# Polish beside design/specs/2026-11-29-deploy-small-list-mods/boundary.md

- `src/RimMandrake/rimflow/build_match.py` `list_repo_mods`: not handled: an OSError from listing a `src/<tier>` folder propagates out of `identity` instead of reading could-not-look (fresh read of 2026-11-29).
- `src/RimMandrake/rimflow/build_match.py` `list_repo_mods`: an explicit tier (`identity --tier`) skips the small list's `also`; a small list whose `also` is not a dict reads as no `also`, not could-not-look; a Biomes member packageId that the closure reaches before `mandrake.rm.biomes` would be listed without `dest`. No current small list produces any of these (all 6 checked, 2026-11-29).
