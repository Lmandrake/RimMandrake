A SteveDesktop slim clone has no png media (sparse checkout !*.png): texture checks (Graffiti T_LINT, v1_live's halo) read red for the clone, not the mod. Restore the mod's pngs with git show HEAD:<path> to test; ./publish's branch move removes them again.

Seen again 2026-12-08 on an Archmagi scratch_clone --slim: certificate --run read WreckedMachines T_ONBOARDING_COMPLETE, Graffiti T_V1_LIVE_VERDICTS and 14 FlowWorks tests red for want of PNGs, green after appending '/src/RimMandrake/<Mod>/**' to .git/info/sparse-checkout and git read-tree -mu HEAD (a pattern ending in '/' alone checked nothing out). Ticket RIMMANDRAKE_RESTAMP_PARKED_MOD_CERTIFICATES_AFTER_PIPELINE_EDITS.
item: RIMMANDRAKE_LIFT_GRAFFITI_HOLD_AND_START_ITS_BUNDLE_WHEN_PREP_LANDS
