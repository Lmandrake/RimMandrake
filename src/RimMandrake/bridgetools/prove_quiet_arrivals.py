#!/usr/bin/env python3
"""prove_quiet_arrivals.py - LIVE proof that a quiet map's calm profile keeps arrivals out (the owner, 2026-12-20, Pyrelands
walk: "We noted that traders came in to the settlement: That should NOT be happening in a quiet test map! Control for that
stuff."). Line RIMMANDRAKE_A_QUIET_WALK_OR_TEST_MAP_GETS_NO_TRADERS; page design/specs/2026-11-23-bridge-v2/boundary.md
(a-category-window-lets-every-incident-of-its-category-through, an-arm-takes-its-lease-from-the-spec-or-else-the-call).

On a debug game of the game you hold (run it under `game_lock.py run <game> -- python3 prove_quiet_arrivals.py <game>`):
  1 the calm armed as walk.py's old call armed it (top-level minutes=240, no spec minutes) reads a 240-min lease
  2 under that calm each arrival incident that can fire now is refused (fired=false) and held by the incident gate by name
  3 the threats-on calm (storyteller excepted, category:ThreatBig/ThreatSmall allowed) refuses the trader caravan and
    lets a threat through (ManhunterPack: the client refuses every raid in a test)
  4 control: with the calm left, the trader caravan fires (the instrument sees an arrival that is let in)
Every fire is forced (IncidentParms.forced skips the storyteller's gates, never TryExecute nor the scene incident gate).
Each row is PASS, FAIL or UNMEASURED (an incident that cannot fire now on this map proves nothing: UNMEASURED).
Prints one line per row and `RESULT PASS|FAIL|UNMEASURED`; exit 0 only on PASS."""
import argparse
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(HERE, "..", "Utils")
WINDOWSAPPS = "/mnt/c/Users/Mandrake/AppData/Local/Microsoft/WindowsApps"
DRIVER = "prove_quiet_arrivals"
LOST_WAIT_S = 3
ARRIVALS = ("TraderCaravanArrival", "VisitorGroup", "TravelerGroup")
THREAT = "ManhunterPack"        # a ThreatBig incident that is no raid: the client refuses every raid in a test (raid_pause.py)
THREATS_ON = {"profile": "standard", "minutes": 240, "except": "storyteller",
              "allowIncidents": "category:ThreatBig*1000000,category:ThreatSmall*1000000"}


def call(game, tool, timeout=120, **p):
    """One bridge call through Windows python (the bridge binds Windows loopback) -> the reply dict, or {"_error": why}."""
    sh = ('eval "$(python3 game_instance.py env %s)" && export PATH="$PATH:%s" && python.exe rimbridge_client.py '
          '--call "$1" --json "$2" --yes-i-know-this-is-live --timeout %d' % (game, WINDOWSAPPS, timeout))
    for again in (True, True, True, False):
        try:
            r = subprocess.run(["bash", "-c", sh, "call", tool, json.dumps(p)], capture_output=True, text=True, errors="replace",
                               timeout=timeout + 60, cwd=UTILS)
        except (OSError, subprocess.SubprocessError) as e:
            return {"_error": "%s: %s" % (tool, e.__class__.__name__)}
        # WSL lost this call before python.exe began (its own words, no output): it never reached the game, so it is made again.
        # A call that answered anything is never made again: the game may have done it.
        if not (again and r.returncode and not r.stdout.strip() and "UtilAcceptVsock" in r.stderr):
            break
        time.sleep(LOST_WAIT_S)
    out = r.stdout + r.stderr
    m = re.search(r"(?m)^\{", out)
    if m:
        try:
            return json.JSONDecoder().raw_decode(out[m.start():])[0]
        except ValueError:
            pass
    return {"_error": "%s rc %d: %s" % (tool, r.returncode, out.strip()[-300:])}


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("game", nargs="?", default="Steve1", help="the game you hold (Steve1, ArchSmall, ...)")
    game = ap.parse_args(argv).game
    rows = []

    def row(name, verdict, why):
        rows.append(verdict)
        print("%-10s %s: %s" % (verdict, name, why), flush=True)

    st = {"success": True}
    if call(game, "rimworld/get_ui_state").get("programState") != "Playing":     # a game in play is used as it is
        st = call(game, "rimworld/start_debug_game_ready", timeout=400, timeoutMs=280000, readiness="mapData", pauseIfNeeded=True)
    if st.get("_error") or st.get("success") is False:
        print("RESULT UNMEASURED: no debug game: %s" % (st.get("_error") or st.get("message")))
        return 2
    for _ in range(120):                    # mapData is not Playing; an incident asked before Playing reads nothing
        if call(game, "rimworld/get_ui_state").get("programState") == "Playing":
            break
        time.sleep(1)
    else:
        print("RESULT UNMEASURED: the debug game did not reach Playing in 120 s")
        return 2
    call(game, "jawa/calm_profile", action="leave", driver=DRIVER)       # nothing armed from an earlier run
    can = {}
    for inc in ARRIVALS + (THREAT,):
        d = call(game, "jawa/fire_incident", incidentDef=inc, dryRun=True, forced=True)
        can[inc] = d.get("canFireNow") is True
        print("           dry run %s: canFireNow=%s %s" % (inc, d.get("canFireNow"), d.get("_error") or ""), flush=True)

    # 1 + 2: the walk's old call: top-level minutes, a spec with none
    a = call(game, "jawa/calm_profile", action="arm", driver=DRIVER, minutes=240, spec=json.dumps({"profile": "standard"}))
    left = a.get("secondsLeft")
    row("1 lease from the call's minutes", "PASS" if a.get("success") and isinstance(left, (int, float)) and 239 * 60 <= left <= 240 * 60 else "FAIL",
        "success=%s secondsLeft=%s %s" % (a.get("success"), left, a.get("message") or ""))
    ctl = {c.get("name"): c.get("status") for c in a.get("controls") or []}
    print("           controls: %s" % ", ".join("%s=%s" % (k, ctl.get(k)) for k in ("storyteller", "incident_gate", "quest_gate", "incident_queue")))
    for inc in ARRIVALS:
        if not can[inc]:
            row("2 %s refused under the calm" % inc, "UNMEASURED", "canFireNow is false on this map: its refusal proves nothing")
            continue
        f = call(game, "jawa/fire_incident", incidentDef=inc, forced=True)
        row("2 %s refused under the calm" % inc, "PASS" if f.get("fired") is False and f.get("canFireNow") is True else "FAIL",
            "fired=%s canFireNow=%s %s" % (f.get("fired"), f.get("canFireNow"), f.get("_error") or f.get("message")))
    r = call(game, "jawa/calm_profile", action="read")
    held_rows = [b.get("what", "") for b in (r.get("breaches") or {}).get("rows") or [] if b.get("kind") == "incident_held"]
    named = [inc for inc in ARRIVALS if can[inc] and any(w.startswith(inc + " held") for w in held_rows)]
    want = [inc for inc in ARRIVALS if can[inc]]
    row("2 each refusal is a gate breach by name", "PASS" if want and named == want else ("UNMEASURED" if not want else "FAIL"),
        "named %s of %s; rows %s" % (named, want, held_rows[-4:]))
    call(game, "jawa/calm_profile", action="leave", driver=DRIVER)

    # 3: threats on, arrivals held
    a = call(game, "jawa/calm_profile", action="arm", driver=DRIVER, spec=json.dumps(THREATS_ON))
    ctl = {c.get("name"): c.get("status") for c in a.get("controls") or []}
    print("           threats-on arm: success=%s storyteller=%s incident_gate=%s %s" % (a.get("success"), ctl.get("storyteller"),
                                                                                         ctl.get("incident_gate"), a.get("message") or ""))
    if can["TraderCaravanArrival"]:
        f = call(game, "jawa/fire_incident", incidentDef="TraderCaravanArrival", forced=True)
        row("3 threats on: the trader caravan refused", "PASS" if f.get("fired") is False and f.get("canFireNow") is True else "FAIL",
            "fired=%s canFireNow=%s" % (f.get("fired"), f.get("canFireNow")))
    else:
        row("3 threats on: the trader caravan refused", "UNMEASURED", "canFireNow is false on this map")
    if can[THREAT]:
        f = call(game, "jawa/fire_incident", incidentDef=THREAT, forced=True)
        row("3 threats on: the threat %s let through" % THREAT, "PASS" if f.get("fired") is True else "FAIL",
            "fired=%s canFireNow=%s category=%s %s" % (f.get("fired"), f.get("canFireNow"), f.get("category"),
                                                       f.get("_error") or f.get("message")))
    else:
        row("3 threats on: the threat %s let through" % THREAT, "UNMEASURED", "canFireNow is false on this map")
    call(game, "jawa/calm_profile", action="leave", driver=DRIVER)

    # 4: control, no calm
    if can["TraderCaravanArrival"]:
        f = call(game, "jawa/fire_incident", incidentDef="TraderCaravanArrival", forced=True)
        row("4 control: with no calm the trader caravan fires", "PASS" if f.get("fired") is True else "FAIL",
            "fired=%s canFireNow=%s %s" % (f.get("fired"), f.get("canFireNow"), f.get("message")))
    else:
        row("4 control: with no calm the trader caravan fires", "UNMEASURED", "canFireNow is false on this map")
    verdict = "FAIL" if "FAIL" in rows else ("UNMEASURED" if "UNMEASURED" in rows else "PASS")
    print("RESULT %s" % verdict)
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
