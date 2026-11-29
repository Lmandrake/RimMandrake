The Pyrelands fixture NS_Pyrelands_site_1_417df172fdb5_visit9small sits on tile 1777, not 193 (the visit 9 scripts' tile). northstar_site.py --reload-only --tile 193 fails in name_colony. Use --site 1 --fingerprint 417df172fdb5 --tag visit9small --tile 1777. Also: after one SiteError, wait about 30 s before the retry, or the bridge's active-client guard refuses it.
item: RIMMANDRAKE_SEPARATE_PYRE_OFF_CONTROL_RED_TWICE_AFTER_REPAIR
home: src/RimMandrake/Pyrelands/northstar_site.py docstring
