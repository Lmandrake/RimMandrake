# live_retired_mutator_ports.py on ArchSmall, RimWorld 1.7.5028, tier pyrelands (20 mods), 2026-12-09 ~22:00 PST
## before fix (a876e07c1e/7cf4f0ab00 script), python.exe: exit 0
PASS: 26 ports load in the running game (control Caves resolves); no config error names one (D:\ClaudeWork\rimmandrake\instances\b\Logs\Player.log)
[bridge split] 0.8 s wall: load 0.0 / ticks 0.0 / reads 0.0 / other 0.0 / outside calls 0.7 s
## after fix e385937bdc, python.exe: exit 0
PASS: 26 ports load in the running game (control Caves resolves); no config error names one (D:\ClaudeWork\rimmandrake\instances\b\Logs\Player.log)
[bridge split] 0.4 s wall: load 0.0 / ticks 0.0 / reads 0.0 / other 0.0 / outside calls 0.4 s
## planted TileMutatorDef/RM_TarLakes_PLANTED_MISSING (LandmarkDef/RM_TarLakes loaded), python.exe: exit 1
FAIL: L2: TileMutatorDef/RM_TarLakes_PLANTED_MISSING does not load in the running game
[bridge split] 0.4 s wall: load 0.0 / ticks 0.0 / reads 0.0 / other 0.0 / outside calls 0.4 s
## WSL python3 (bridge unreachable): exit 2
UNMEASURED: the bridge is not reachable: cannot reach the bridge from WSL, and no amount of retrying will fix it.
## selftest before fix: exit 1
ok    the port map has a name shared by a mutator and a landmark (the case below is real) 
ok    every port loads: exit 0 
FAIL  a missing mutator whose landmark twin loads: exit 1 rc=0 PASS: 26 ports load in the running game (control Caves resolves); no config error names one (<temp Player.log>)

FAIL  a missing landmark whose mutator twin loads: exit 1 rc=0 PASS: 26 ports load in the running game (control Caves resolves); no config error names one (<temp Player.log>)

FAIL  a missing port: exit 1 PASS: 26 ports load in the running game (control Caves resolves); no config error names one (<temp Player.log>)

ok    a config error naming a port: exit 1 
ok    the vanilla control does not resolve: exit 2 
ok    a package absent from the running list: exit 2 
FAIL  an unreachable bridge: exit 2, never 1 rc=raised RimBridgeError 
FAIL: 4 case(s): a missing mutator whose landmark twin loads: exit 1, a missing landmark whose mutator twin loads: exit 1, a missing port: exit 1, an unreachable bridge: exit 2, never 1
## selftest after fix: exit 0
ok    the port map has a name shared by a mutator and a landmark (the case below is real) 
ok    every port loads: exit 0 
ok    a missing mutator whose landmark twin loads: exit 1 
ok    a missing landmark whose mutator twin loads: exit 1 
ok    a missing port with no twin: exit 1 
ok    a config error naming a port: exit 1 
ok    the vanilla control does not resolve: exit 2 
ok    a package absent from the running list: exit 2 
ok    an unreachable bridge: exit 2, never 1 
PASS: all cases
