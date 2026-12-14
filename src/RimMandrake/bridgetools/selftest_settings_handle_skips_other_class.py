"""selftest_settings_handle_skips_other_class.py - jawa/mod_settings_field must not ask a Mod handle for a settings
class it does not hold. GimmeSomeSlack's one assembly has two handles (GimmeSomeSlackMod -> GimmeSomeSlackSettings,
AerialLinesMod -> AerialSettings); asking the first for AerialSettings made Verse.Mod.GetSettings log a red
"attempted to read two different settings classes" (6 lines in Steve2's Player.log, 2026-12-14). The danger guarded:
a read-only settings snapshot writes red errors that a scene's log budget counts against the mod.
Source-shape check: FindModSettingsInstance reads the handle's cached `modSettings` and skips a handle that holds
another class before it invokes GetSettings.
"""
import os
import re
import sys

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "JawaBench.BridgeTools", "JawaBenchModSettingsFieldTools.cs")
s = open(SRC, encoding="utf-8").read()
m = re.search(r"private static object FindModSettingsInstance\(Type settingsType\)\s*\{(.*?)\n        \}\n", s, re.S)
fails = []
if not m:
    fails.append("FindModSettingsInstance not found")
else:
    body = m.group(1)
    cached = body.find('"modSettings"')
    invoke = body.find("getSettings.Invoke(")
    if cached < 0:
        fails.append("does not read the handle's cached modSettings field")
    if invoke < 0:
        fails.append("no getSettings.Invoke left (the first-time read must still create the settings)")
    if cached >= 0 and invoke >= 0 and cached > invoke:
        fails.append("reads the cache only after GetSettings was invoked")
    if not re.search(r"\.GetType\(\)\s*!=\s*settingsType", body):   # Verse.Mod.GetSettings compares the exact type
        fails.append("no exact-type test of the cached settings against settingsType")
if fails:
    print("FAIL", *fails, sep="\n  ")
    sys.exit(1)
print("OK mod_settings_field skips a handle that holds another settings class")
