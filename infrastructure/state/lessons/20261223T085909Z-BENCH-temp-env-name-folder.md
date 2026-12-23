TEMP is a folder path in seat and helper shells on Archmagi, so a script must not read TEMP from the environment as its own parameter (SleepingIce tools/make_site.py crashed on float(TEMP) and left the debug start map current, 2026-12-23). Give a script parameter a name of its own, such as SITE_TEMP.
item: RIMMANDRAKE_HANSOLO_LANDER_SLEEPINGICE_0_2_3_FROM_NOMAD
home: infrastructure/state/facts/tool_traps.md
