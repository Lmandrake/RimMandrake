The checked-in src/RimMandrake/rimflow/mod_owner_hold.json is a stub with no holds list since 7eb0839ba5 (2026-12-02); any reader that passes MOH.PATH to load()/load_file() gets Unreadable, not the holds. designer_cleanse._hold_refusal refuses every mod for this reason, and maturation_convergence.quiet_mods silently quiets no held mod. Read holds with mod_owner_hold.load() or held(mod) with no path.
item: RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT
home: NONE
