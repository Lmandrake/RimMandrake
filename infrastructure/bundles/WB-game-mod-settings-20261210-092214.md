# WB-game-mod-settings-20261210-092214

State: done. 1 member, 1 closed.

- `SETTINGS_KIT_BUILD_GREY_SWITCHES_AT_LAST`: done 2026-12-10 (validated -> done at the built sha 5d0b1adbe8). A1: the kit
  and screens selftests PASS, GSS and Pyrelands DLL stamps MATCH. A2 live: testq J20261210T100345Z-d83ca1
  (settings_kit_greying_live.py, GSS and Pyrelands: click live with master on, inert with master off, value kept) and a
  fresh rm-judge on the four captures (gss=PASS, pyrelands=PASS). A3 live: testq J20261210T094618Z-4fa9aa
  (gss_reset_all_live.py, both GSS tabs: asks, Go back no change, Confirm resets all 51 settings). Instruments landed at
  c67693aa55 and 919a7c33f1 with fake-bridge selftests; fresh-reader repairs 5d0b1adbe8 (verify the active tab) and
  5cf4f4599b (capture folder made first); polish e98b4fc020.

Next: nothing in this bundle.
