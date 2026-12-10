## spec

Design: `design/specs/2026-12-10-lean-live-visits/design.md`, Part G and the rules of a live scene. Read the whole page first; the user's words are on the items that the page's last section names.
Write the boundary page before the code (`CLAUDE.md` §Code is clean when its promises are tested). Build on what
exists. A defect with a known fix that you meet is fixed in your run. Switch the built thing on; do not ship it disabled.

Port each mod's live tests, one bundle for each mod, in the order in which mods next reach a live visit: Wrecked Machines, Direct Sun, Explosive Knockback, Ignition, Utility Creatures, FlowWorks, Pyrelands, Gimme Some Slack, then the rest. For each mod: apply the four rules of a live scene (cover, diagnostic, few, spoiled is not failed), cut scenes that only walk the same code path as another, declare what each scene disturbs, build its range and rehearse every scene. Delete the mod's old staging code; convert nothing that the rules cut. Narrow each check's declaration in `exercises.json` to what its readings decide.

## verify

Acceptance test: for each mod, `report_cards.py live-gate <Mod>` reads every scene rehearsed on the current range, and a grep finds no staging code of the mod outside the scene library; the count of scenes before and after is in the port's record.
