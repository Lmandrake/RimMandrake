"""modcheck.runner -- drives one `modcheck run <mod> [<mod>...]` session.

Per design/RimMandrake/mod_validation_runner_spec.md §2: capture the current
ModsConfig, swap to MINIMAL + the mods under test, restart to a quicktest
map, take the bridge lock, run each mod's suite in order, release. The run
leaves the composed list in ModsConfig: there is no restore step (the owner,
2026-10-24).

This module is real orchestration code, not a simulation: `run()` shells out
to `modlist_swap.py` and `rimflow`, and drives a live `rimdrive.Session`.

`run_suite()` (the part that actually drives the game) RAN LIVE 2026-09-12
against the Pits mod -- see MOD_VALIDATION_PIT_PILOT_1's item file for that
run's own findings. `run()`'s modlist-swap path (`swap_to_test_list()`) and the `rimflow` calls (`emit_verify()`/
`file_findings()`) were fixed after a live crash (subprocess targets that
need plain `python3` were being launched via `sys.executable`, which is
`python.exe` in the process that can actually drive the bridge) but have
NOT been re-exercised live after that fix -- the successful Pits run
called `load_validation()`/`run_suite()` directly, bypassing `run()`'s
orchestration entirely, once the swap path was found broken. Whoever next
runs `cli.py run <mod>` for real is the first live test of the fixed
subprocess targets.

Every function below that does not itself need a socket is written to be
called and asserted on in isolation, which is what `selftest.py` does.
"""
import json
import os
import subprocess
import re
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_UTILS = os.path.dirname(_HERE)
if _UTILS not in sys.path:
    sys.path.insert(0, _UTILS)
import time_budget  # noqa: E402  (the one home of the bridge call limit)
from rimbridge_client import WSL_NO_ROUTE  # noqa: E402  (no route to the bridge: could not look, never a list gap)

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(_UTILS)))
RIMFLOW_CLI = os.path.join(ROOT, "src", "RimMandrake", "rimflow", "cli.py")
MODLIST_SWAP = os.path.join(_UTILS, "modlist_swap.py")
SHEET_DIR = os.path.join(ROOT, "Transient", "modcheck")
QUICKTEST_STARTER = os.path.join(os.path.dirname(_UTILS), "bridgetools", "prove_quicktest_world.py")
GAME_LOCK = os.path.join(ROOT, "src", "RimMandrake", "rimflow", "game_lock.py")
GAME_INSTANCE = os.path.join(_UTILS, "game_instance.py")


def chain_paused(mod, chain):
    """-> what this chain stages when it is a paused raid chain, else None (rimflow/raid_pause.py; owner, 2026-11-23)."""
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "rimflow")
    if d not in sys.path:
        sys.path.append(d)
    import raid_pause
    return raid_pause.chain_paused(mod, chain)


def raid_component(what):
    """-> the one NOT_RUN component of a paused raid chain."""
    from suite import Component, NOT_RUN, RAID_PAUSED  # noqa: E402
    comp = Component("<raid chain, not run>", None, False)
    comp.verdict, comp.execution = NOT_RUN, "not_run"
    comp.detail = "%s: the chain stages %s" % (RAID_PAUSED, what)
    return comp


def _wsl_path(p):
    """`D:\\Luke\\dev\\x` -> `/mnt/d/Luke/dev/x` (a POSIX path passes through unchanged)."""
    import re
    u = re.match(r"^[\\/]{2}wsl(?:\.localhost|\$)[\\/][^\\/]+[\\/](.*)$", p)  # \\wsl.localhost\Ubuntu\home\... (ext4 seat clone)
    if u:
        return "/" + u.group(1).replace("\\", "/")
    m = re.match(r"^([A-Za-z]):[\\/](.*)$", p)
    if not m:
        return p
    return "/mnt/%s/%s" % (m.group(1).lower(), m.group(2).replace("\\", "/"))


def py_cmd(script, *args):
    """Command line for a script that must run under POSIX python3 (rimflow, deploy_custom_mods,
    game_lock and game_instance import `fcntl`). Under Windows python.exe -- the only place the bridge is
    reachable -- it is shelled through `wsl.exe python3` with the script path translated; elsewhere plain `python3`."""
    if os.name == "nt":
        return ["wsl.exe", "python3", _wsl_path(script)] + [str(a) for a in args]
    return ["python3", script] + [str(a) for a in args]


def _run_modlist_swap(*args):
    """Run modlist_swap.py directly under this interpreter (native python.exe on Windows, python3 on POSIX).
    HARNESS_REPAIR_CAUSE_17704C88_2: atomic_copy guards fcntl so modlist_swap runs natively on Windows without
    a nested python.exe -> wsl.exe round-trip (which timed out with Wsl/Service/WSAETIMEDOUT on SteveDesktop)."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    return subprocess.run([sys.executable, MODLIST_SWAP] + [str(a) for a in args],
                          cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env,
                          timeout=120)  # budget: class=call


PLAYING_PATIENCE_S = 240        # how long ensure_playing_map keeps asking a game that does not answer yet


class LaunchGateRefused(RuntimeError):
    """The launch gate read the RUNNING game's Player.log and refused to start a map on it. That log belongs to whatever
    list the game loaded, which run() must compare with its own before the refusal counts against this job."""


def ensure_playing_map(dry_run=False, _client=None, _starter=None, _gate=None, _patience_s=PLAYING_PATIENCE_S,
                       _sleep=time.sleep):
    """If the bridge reports no Playing map, run the existing quicktest-world starter
    (`bridgetools/prove_quicktest_world.py`, exit 0 = Playing with a world) under THIS interpreter. The runner
    used to assume a map already existed (MEASURED 2026-10-01). A Playing map with zero live colonists counts as no map:
    main menu, then the starter (RUNNER_COLONY_REVIVE_NOBODY_HOME). Returns "playing" | "started" | "restarted" |
    "dry-run".
    Raises RuntimeError when the bridge cannot be asked or the starter fails -- never guesses."""
    if dry_run:
        return "dry-run"
    state = None
    # A game still loading answers get_ui_state late (5 testq jobs 2026-10-30 08:10-08:30 died on one 30 s timeout
    # while the game was in a long load event). It is a read: ask again until PLAYING_PATIENCE_S has passed.
    give_up = time.time() + _patience_s
    while True:
        try:
            if _client is None:
                import rimbridge_client as rb
                host, port, token = rb.resolve_endpoint()
                c = rb.RimBridge(host=host, port=port, token=token)
                c.connect()
                # kept only once connected: a client kept after a failed connect() answered every retry "never connected",
                # hiding the first, real error (live 2026-11-13: "cannot reach the bridge from WSL" became 240 s of that)
                _client = c
            r = _client.call("rimworld/get_ui_state", {}) or {}
            if isinstance(r, dict) and r.get("content"):
                r = json.loads(r["content"][0]["text"])
            state = r.get("programState")
            break
        except Exception as e:  # noqa: BLE001
            if time.time() >= give_up:
                raise RuntimeError("ensure_playing_map: cannot ask the bridge for programState after %d s (%s: %s)"
                                   % (_patience_s, type(e).__name__, e))
            print("[modcheck] ensure_playing_map: get_ui_state failed (%s: %s); the game may be loading, asking "
                  "again" % (type(e).__name__, e), file=sys.stderr, flush=True)
            _sleep(10)
    restart = False
    if state == "Playing":
        # RUNNER_COLONY_REVIVE_NOBODY_HOME: a Playing map with no live colonist is no usable map. It used to be reused
        # forever, so the canary went red twice and paused the testq lane (2026-10-29 02:44-03:28, fixed by hand with
        # rw_game.sh down). An unreadable roster is never read as empty: that map is left alone.
        try:
            live = _live_colonists(_client)
        except Exception as e:  # noqa: BLE001
            live = None
            print("[modcheck] ensure_playing_map: roster unreadable (%s: %s); keeping the Playing map"
                  % (type(e).__name__, e), file=sys.stderr, flush=True)
        if live is None or live > 0:
            return "playing"
        print("[modcheck] ensure_playing_map: the Playing map has NO live colonist; going to the main menu and "
              "starting a fresh quicktest before any canary", file=sys.stderr, flush=True)
        _rb_call(_client, "rimworld/go_to_main_menu", {})
        restart = True
    # Never start a map on top of a broken load: our own C# types missing => null thingClass => 'Error while generating map'.
    import launch_gate  # noqa: E402
    gate = _gate() if _gate else launch_gate.check_player_log()
    if not gate["ok"]:
        raise LaunchGateRefused("launch gate REFUSES to start a map: %s" % "; ".join(gate["problems"]))
    starter = _starter or (lambda: subprocess.run([sys.executable, QUICKTEST_STARTER], cwd=ROOT,
                                                  capture_output=True, text=True))
    r = starter()
    if r.returncode != 0:
        raise RuntimeError("quicktest world start FAILED (programState was %r%s): %s"
                           % (state, ", no live colonist" if restart else "", (r.stdout + r.stderr).strip()[-500:]))
    if restart:
        live = _live_colonists(_client)
        if live == 0:
            raise RuntimeError("ensure_playing_map: a fresh quicktest still has no live colonist")
        return "restarted"
    return "started"


def active_mods(config_path=None):
    """-> lower-case packageIds of ModsConfig's <activeMods>, parsed (never a regex over <li>, which also matches
    <knownExpansions>)."""
    import xml.etree.ElementTree as ET
    if config_path is None:
        from game_paths import MODS_CONFIG
        config_path = MODS_CONFIG
    node = ET.parse(config_path).getroot().find("activeMods")
    if node is None:
        raise RuntimeError("%s has no <activeMods>" % config_path)
    return [(li.text or "").strip().lower() for li in node.findall("li") if (li.text or "").strip()]


def load_gap(want, running, exact, alias=None):
    """Pure. `want`: the packageIds the run needs loaded; `running`: the running load's ids (lower) or None (unread).
    exact=True: the running load must EQUAL `want` (the composed ModsConfig); False: only hold it (MODCHECK_KEEP_MODLIST,
    the owner's list, which run() never composes). A folded member counts as loaded through its composed mod.
    -> [] when the load fits, else the reasons it does not."""
    if running is None:
        return ["jawa/running_mods could not be read"]
    alias = alias or {}
    running = {p.lower() for p in running}
    want = [p.lower() for p in want]
    missing = [p for p in want if p not in running and alias.get(p) not in running]
    gap = ["not loaded: %s" % ", ".join(missing)] if missing else []
    if exact:
        held = set(want) | {alias[p] for p in want if p in alias}
        extra = sorted(p for p in running if p not in held)
        if extra:
            gap.append("loaded but not composed: %s%s" % (", ".join(extra[:12]),
                                                          " (+%d more)" % (len(extra) - 12) if len(extra) > 12 else ""))
    return gap


def keep_want(package_ids, own_id, chain_names, without_mod_chains, keep):
    """Pure. The packageIds a run must find loaded: `package_ids`, less the mod's own id `own_id` only on a kept list
    (keep) when every chain of the run declares without_mod (suite.chain(without_mod=True): a maker of a save from
    before the mod, which runs on its tier without the mod). A composed list, an empty run, or a run with any other
    chain keeps every id (selftest_keep_without_mod.py)."""
    names = list(chain_names or ())
    if keep and names and own_id and set(names) <= set(without_mod_chains or ()):
        return [p for p in package_ids if p.lower() != own_id.lower()]
    return list(package_ids)


def verify_loaded_list(package_ids, keep, _client=None, _config_path=None, _roots=None):
    """MODCHECK_SESSION_FIX_STALE_LIST_ACCEPTED: ModsConfig names the NEXT load, so a game already Playing when run()
    composed its list may still be on the PREVIOUS one, and a chain run there certifies the wrong list. Read the
    RUNNING load (jawa/running_mods) and compare: composed (not keep) -> it must equal ModsConfig's activeMods, which
    compose_test_list just wrote; keep -> it must hold `package_ids`. -> [] when it fits, else the reasons (the caller
    records the mod UNMEASURED). Never raises: an unreadable load is itself a reason."""
    try:
        want = list(package_ids) if keep else active_mods(_config_path)
    except Exception as e:  # noqa: BLE001
        return ["ModsConfig activeMods unreadable (%s: %s)" % (type(e).__name__, e)]
    try:
        import live_def_check  # noqa: E402
        if _client is None:
            import rimbridge_client as rb
            host, port, token = rb.resolve_endpoint()
            _client = rb.RimBridge(host=host, port=port, token=token)
            _client.connect()
        running = live_def_check.running_ids(_rb_call(_client, "jawa/running_mods", {"details": False, "assembly": ""}))
        alias = live_def_check.aliases()
    except Exception as e:  # noqa: BLE001
        return ["jawa/running_mods raised (%s: %s)" % (type(e).__name__, e)]
    gap = load_gap(want, running, exact=not keep, alias=alias)
    if gap and running is not None:
        held = {p.lower() for p in running}
        absent = not_installed([p for p in want if p not in held and alias.get(p) not in held],
                               installed_ids(_roots), alias)
        if absent:
            gap.insert(0, NOT_INSTALLED + ", ".join(absent))
    return gap


#: MODCHECK_STALE_LOAD_FIX_UNINSTALLED_MOD: the first reason verify_loaded_list gives when a composed id that the
#: running load lacks has no folder on this host. RimWorld drops such an id at every load, so it is its own cause
#: (mod_not_installed), never stale_load: a restart cannot load it (Steve canary J20261104T074700Z-42d8eb,
#: ray1203.simplecamerasetting in MINIMAL but not installed, ended INVALID stale_load after a wasted restart).
NOT_INSTALLED = "mod_not_installed: no folder on this host holds "


def install_roots():
    """The folders RimWorld reads mods from on this host: the game's Mods, the Steam workshop, the game's Data (Core
    and the DLCs). -> [] when game_paths cannot name them."""
    try:
        import game_paths as _gp
        return [r for r in (getattr(_gp, n, None) for n in ("LOCAL_MODS", "WORKSHOP", "GAME_DATA")) if r]
    except Exception:  # noqa: BLE001
        return []


def installed_ids(roots=None):
    """-> lower-case packageIds of every `<root>/<folder>/About/About.xml` under the install roots, or None when the
    instrument cannot see (no root readable, or a scan that found no id at all: a blind scan must not call every
    composed mod uninstalled)."""
    import xml.etree.ElementTree as ET
    roots = install_roots() if roots is None else roots
    out, seen = set(), False
    for root in roots:
        try:
            names = os.listdir(root)
        except OSError:
            continue
        seen = True
        for n in names:
            about = os.path.join(root, n, "About", "About.xml")
            try:
                node = ET.parse(about).getroot().find("packageId")
            except (OSError, ET.ParseError):
                continue
            if node is not None and (node.text or "").strip():
                out.add(node.text.strip().lower())
    return out if seen and out else None


def not_installed(missing, installed, alias=None):
    """Pure. -> the ids of `missing` (composed, not running) that no install root holds, itself or through its
    composed mod (alias); [] when `installed` is None (unmeasured: the caller keeps the stale_load reading). Core
    and DLC ids (`ludeon.*`) are always installed: every DLC is assumed."""
    if installed is None:
        return []
    alias = alias or {}
    return [p for p in missing if not p.startswith("ludeon.") and p not in installed and alias.get(p) not in installed]


def prune_uninstalled(package_ids, config_path=None, installed=None, alias=None, _scan=None):
    """Drop from ModsConfig's <activeMods> each id that this host cannot load: no install root holds it (itself, or
    through its composed mod), it is not a DLC (`ludeon.*`, every DLC is assumed), and it is not an id of the mods
    under test (`package_ids`: those are deployed after the list is written, and a missing one must stay visible as
    mod_not_installed). RimWorld drops such an id at every load anyway, so the load does not change; the list stops
    naming a mod the running load can never hold. MINIMAL named kutte.stairs, which no folder on Archmagi holds, and
    every composed run there read mod_not_installed (2026-11-25, ArchSmall). -> the ids dropped, each printed.
    installed=None reads the install roots (_scan, default installed_ids); a blind scan (None) drops nothing."""
    import re
    if config_path is None:
        from game_paths import MODS_CONFIG
        config_path = MODS_CONFIG
    if installed is None:
        installed = (_scan or installed_ids)()
    if installed is None:
        print("modcheck: install roots could not be read; the list is left as composed", flush=True)
        return []
    if alias is None:
        try:
            import live_def_check  # noqa: E402
            alias = live_def_check.aliases()
        except Exception:  # noqa: BLE001 - no alias map: an id folded into a composed mod reads as its own folder
            alias = {}
    keep = {p.lower() for p in package_ids}
    gone = [p for p in not_installed(active_mods(config_path), installed, alias) if p not in keep]
    if not gone:
        return []
    with open(config_path, encoding="utf-8") as f:
        xml = f.read()
    m = re.search(r"<activeMods>.*?</activeMods>", xml, re.S)
    block = m.group(0)
    for p in gone:
        block = re.sub(r"\s*<li>\s*%s\s*</li>" % re.escape(p), "", block, flags=re.I)
    xml = xml[:m.start()] + block + xml[m.end():]
    tmp = config_path + ".modcheck.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(xml)
    os.replace(tmp, config_path)
    print("PRUNED: %s: no folder on this host holds %s; RimWorld drops %s at load, so the list no longer names %s"
          % (os.path.basename(config_path), ", ".join(gone), "it" if len(gone) == 1 else "them",
             "it" if len(gone) == 1 else "them"), flush=True)
    return gone


def _rb_call(client, tool, args):
    """One bridge call through a raw rimbridge_client.RimBridge -> its dict reply (MCP content unwrapped)."""
    r = client.call(tool, args) or {}
    if isinstance(r, dict) and r.get("content"):
        r = json.loads(r["content"][0]["text"])
    return r if isinstance(r, dict) else {}


def _colonists(client):
    """-> (live, dead) colonist counts, or (None, None) when the roster cannot be read whole (never read a failed or
    truncated list as 'no colonist')."""
    import helpers as _H  # noqa: E402
    r = _rb_call(client, "jawa/list_pawns", {"includeHealth": False, "includeCorpses": True, "limit": 500})
    if not r.get("success") or r.get("truncated"):
        return None, None
    col = [p for p in r.get("pawns") or [] if _H.is_colonist(p)]
    return sum(1 for p in col if not p.get("dead")), sum(1 for p in col if p.get("dead"))


def _live_colonists(client):
    """-> int, or None when the roster cannot be read whole."""
    return _colonists(client)[0]


RESTORE_PATIENCE_S = 420.0   # hang guard on a restored map's readiness and profile, far above a real start (the 420 s of
                             # every loader here, _load_site_again); never a speed bar


def _await_restored_map(client, name, patience_s, sleep):
    """A fresh map answers start_debug_game_ready while it is still being made, and the companion reads 'campaign' until
    its TPS lifecycle enters the game (J20261125T082455Z-f27001: ensure_test_profile refused the run right after the
    restore). Wait for a settled map, then for the TEST profile; raise naming the driver when either never comes."""
    from await_lifecycle import await_lifecycle  # noqa: E402
    def call(tool, **p):
        return _rb_call(client, tool, p)
    lc = await_lifecycle(call, "map_ready", patience_s, settle=True, sleep=sleep)
    if not lc.ok:
        raise RuntimeError("driver %s: the fresh debug map never got ready: %s" % (name, lc.reason))
    give_up, eff = time.monotonic() + patience_s, None
    while True:
        eff = _rb_call(client, "jawa/companion_handshake", {}).get("effectiveProfile")
        if eff == "test":
            return
        if time.monotonic() >= give_up:
            raise RuntimeError("driver %s: the fresh debug map's companion profile is %r, not 'test', after %d s"
                               % (name, eff, patience_s))
        sleep(2)


def ensure_live_colony(rec, _client=None, _patience_s=RESTORE_PATIENCE_S, _sleep=time.sleep):
    """After each live driver (STEVE_LANE_FIX_DEAD_COLONY_CANARY_RED): the map must still hold a live colonist.
    droid_dig_live vanished the whole colony and its own pawns, and the vanilla canary, which runs after the drivers,
    read "no live colonist" and voided every live chain of the job -- and, the game being kept, of the next jobs too
    (SteveDesktop 2026-10-26..29, J20261029T181522Z-6dc94b and the sweep -8afa44). A driver that leaves none is named
    (rec["colony"], a log line, validity.COLONY_BREAKERS for the canary's text) and the session is given a fresh debug
    map, the same start the drivers' own --fresh-map does; a map that still has no colonist after that raises, so the
    canary goes red naming the driver. A driver that leaves a colonist CORPSE beside live colonists spoils the site the
    same way (HARNESS_REPAIR_CAUSE_4AFBF8A2_3: suspension_bridge_proof, testq J20261124T073045Z-a73766: the first site
    hold read "dead colonists" and every chain of the job was UNMEASURED): it gets the same fresh map, and a fresh map
    that still holds a colonist corpse raises. Returns "ok" | "restored"; an unreadable roster is recorded, never
    guessed."""
    if _client is None:
        import rimbridge_client as rb
        host, port, token = rb.resolve_endpoint()
        _client = rb.RimBridge(host=host, port=port, token=token)
        _client.connect()
    n, dead = _colonists(_client)
    rec["colony"] = {"live": n}
    if n is None:
        rec["colony"]["unread"] = "list_pawns failed or truncated"
        return "unread"
    if n > 0 and not dead:
        return "ok"
    name = rec.get("driver") or "?"
    if n == 0:
        import validity as _V  # noqa: E402
        _V.COLONY_BREAKERS.append(name)
        rec["colony"]["left_no_colonist"] = True
        what = "LEFT NO LIVE COLONIST"
    else:
        rec["colony"]["left_dead"] = dead
        what = "LEFT %d COLONIST CORPSE(S)" % dead
    print("[modcheck] driver %s %s: starting a fresh debug map before the canary" % (name, what),
          file=sys.stderr, flush=True)
    _rb_call(_client, "rimworld/go_to_main_menu", {})
    _rb_call(_client, "rimworld/start_debug_game_ready",
             {"readiness": "playable", "pauseIfNeeded": True, "timeoutMs": 280000})
    _await_restored_map(_client, name, _patience_s, _sleep)
    n2, dead2 = _colonists(_client)
    rec["colony"]["restored_live"], rec["colony"]["restored_dead"] = n2, dead2
    if not n2:
        raise RuntimeError("driver %s left no live colonist and a fresh debug map has %s" % (name, n2))
    if dead2:
        raise RuntimeError("driver %s left a colonist corpse and a fresh debug map still holds %d" % (name, dead2))
    return "restored"




def ensure_test_profile(_client=None):
    """Refuse to run when the loaded companion's effective profile is not TEST.
    Night 2026-10-16: every safe_advance came back `refused` (CAMPAIGN profile) and three suites recorded every
    time-advancing chain UNMEASURED as a 'surprise'. That is the harness's own state, not a disturbance, so the run
    stops before any chain with the companion's reason. expiresUtc is not read: the companion ignores it since
    f3c90ff50c (RIMMANDRAKE_REMOVE_GRANT_EXPIRY_CHECKS_ONCE_FOUR_COMPANIONS_REDEPLOYED).
    Returns the effective profile; raises RuntimeError otherwise."""
    try:
        if _client is None:
            import rimbridge_client as rb
            host, port, token = rb.resolve_endpoint()
            _client = rb.RimBridge(host=host, port=port, token=token)
            _client.connect()
        r = _client.call("jawa/companion_handshake", {}) or {}
        if isinstance(r, dict) and r.get("content"):
            r = json.loads(r["content"][0]["text"])
        if not isinstance(r, dict):
            raise TypeError("handshake body is %s" % type(r).__name__)
    except Exception as e:  # noqa: BLE001
        raise RuntimeError("ensure_test_profile: cannot read jawa/companion_handshake (%s: %s)" % (type(e).__name__, e))
    finally:
        try:
            getattr(_client, "close", lambda: None)()
        except Exception:  # noqa: BLE001
            pass
    eff = r.get("effectiveProfile")
    if eff != "test":
        raise RuntimeError("companion profile is %r, not 'test' (%s); test-only tools such as jawa/safe_advance are "
                           "refused. Set %s to a test profile." % (eff, r.get("profileWhy"), r.get("profileFile")))
    return eff


def find_mod_dir(mod_folder_name):
    """A mod's source folder, by its repo folder name (not packageId) --
    `src/RimMandrake/<Folder>` or `src/RimStarWars/<Folder>` or
    `src/RimUtinni/<Folder>`, whichever exists. Refuses ambiguity rather
    than guessing between two tiers that both have a folder of this name."""
    hits = []
    for tier in ("RimMandrake", "RimStarWars", "RimUtinni"):
        cand = os.path.join(ROOT, "src", tier, mod_folder_name)
        if os.path.isdir(cand):
            hits.append(cand)
    if not hits:
        raise RuntimeError("no mod folder named %r under src/{RimMandrake,"
                           "RimStarWars,RimUtinni}" % mod_folder_name)
    if len(hits) > 1:
        raise RuntimeError("ambiguous: %r exists in more than one tier: %s"
                           % (mod_folder_name, hits))
    return hits[0]


def load_validation(mod_dir):
    """Import `validation.py` from `mod_dir` and return its `suite`
    (a `modcheck.suite.Suite`). Refuses a validation.py with no module-level
    `suite` -- a script that defines chains but never assigns them to that
    name would otherwise silently validate nothing."""
    import importlib.util
    path = os.path.join(mod_dir, "validation.py")
    if not os.path.isfile(path):
        raise RuntimeError("%s has no validation.py" % mod_dir)
    spec = importlib.util.spec_from_file_location(
        "modcheck_validation_%s" % os.path.basename(mod_dir), path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    suite = getattr(mod, "suite", None)
    if suite is None:
        raise RuntimeError(
            "%s defines no module-level `suite` -- nothing to run" % path)
    return suite


def declared_but_missing(environ=None):
    """The MODCHECK_* names WSLENV declares to cross into this process that this process does not hold. A sender that
    lists `MODCHECK_KEEP_MODLIST/u` in WSLENV MEANT to pass it; when the variable did not arrive (2026-11-15: a
    WSLENV=VAR/u hop to python.exe dropped it silently) the run took the normal path and wrote the owner's full list
    to ModsConfig. Name it instead of falling back."""
    env = os.environ if environ is None else environ
    names = [n.split("/", 1)[0] for n in (env.get("WSLENV") or "").split(":") if n]
    return [n for n in names if n.startswith("MODCHECK_") and n not in env]


def keep_modlist(environ=None):
    """MODCHECK_KEEP_MODLIST=1 (set by the testq archmagi lane): the game is ALREADY running on the owner's list, and
    ModsConfig only names the NEXT load, so run() neither swaps to MINIMAL nor composes nor restores it -- the
    owner's ModsConfig is never written, so there is nothing for a stopped run to leave behind
    (TESTQ_ARCHMAGI_FIX_OWNER_MODLIST_SWAP). Raises when WSLENV declares a MODCHECK_ variable that did not arrive."""
    missing = declared_but_missing(environ)
    if missing:
        raise RuntimeError("WSLENV declares %s but %s not set in this process: the variable was dropped crossing "
                           "WSL/Windows; refusing to fall back to the normal path (it would rewrite ModsConfig)"
                           % (", ".join(missing), "it is" if len(missing) == 1 else "they are"))
    return (os.environ if environ is None else environ).get("MODCHECK_KEEP_MODLIST") == "1"


def restore_full():
    """Write FULL.LATEST to ModsConfig, only when a caller asks for it by name (`prep_wsl.py --restore`).
    `run()` never calls it. A failure is loud and never swallowed."""
    r = _run_modlist_swap("--restore", "--apply")
    if r.returncode != 0:
        raise RuntimeError("modlist_swap.py --restore --apply FAILED: %s"
                           % (r.stdout + r.stderr).strip())
    return r


def mod_package_id(mod_dir):
    """The packageId from the mod's About/About.xml -- the FIRST <packageId>
    in document order is the mod's own (later ones belong to <modDependencies>
    entries, as in Pits' About.xml where Ludeon.RimWorld appears below)."""
    import re
    about = os.path.join(mod_dir, "About", "About.xml")
    with open(about, encoding="utf-8") as f:
        m = re.search(r"<packageId>\s*([^<\s]+)\s*</packageId>", f.read())
    if not m:
        raise RuntimeError("%s has no <packageId>" % about)
    return m.group(1).lower()


def mod_dependency_ids(mod_dir):
    """Hard `<modDependencies>` packageIds of the mod's About.xml, lowercased, in document order, minus the
    base game and DLCs (`Ludeon.*`, always in the list) and the mod's own id. `run()` composes these BEFORE
    the mod: appending only the mod's own id left every donor gene / def a suite depends on out of the load
    (MEASURED 2026-10-01: StarWarsRaces read 24 of its xenotype's 38 genes). RimWorld drops an id whose
    folder is not installed, so a missing dependency stays visible only as the suite's own failure."""
    import re
    about = os.path.join(mod_dir, "About", "About.xml")
    with open(about, encoding="utf-8") as f:
        xml = f.read()
    own = mod_package_id(mod_dir)
    m = re.search(r"<modDependencies>(.*?)</modDependencies>", xml, re.S)
    out = []
    for pid in re.findall(r"<packageId>\s*([^<\s]+)\s*</packageId>", m.group(1) if m else ""):
        pid = pid.lower()
        if pid.startswith("ludeon.") or pid == own or pid in out:
            continue
        out.append(pid)
    return out


def composed_into(mod_folder):
    """`None`, or `(compose_name, packageId)` when this dev folder ships FOLDED INTO a composed mod
    (Biomes.compose.json): such a folder is refused as a standalone deploy and its own packageId is not a
    mod the game can load, so the run must deploy the composed mod and compose ITS id instead."""
    sys.path.insert(0, _UTILS)
    import biomes_compose
    src = os.path.join(ROOT, "src")
    try:
        manifest = biomes_compose.load_manifest(src)
        folded = biomes_compose.folded_sources(src)
    except Exception:     # noqa: BLE001 - a broken manifest must not hide an ordinary mod
        return None
    if not manifest or mod_folder not in folded:
        return None
    return "biomes", manifest["about"]["packageId"].lower()


def tier_package_ids(mod_folder):
    """The `want` packageIds of the `modset_builder` tier named after `mod_folder` (lowercased), or `[]`.
    A COMPOSED biome has no standalone closure of its own: its walk needs the Utinni patch layer and the
    bestiary too, and `modset_builder` already records exactly that per biome (MODCHECK_COMPOSED_BIOMES_LIST_1)."""
    sys.path.insert(0, _UTILS)
    try:
        import modset_builder
        tier = modset_builder.TIERS.get(mod_folder.lower())
    except Exception:     # noqa: BLE001 - a broken tier table must not hide an ordinary mod
        return []
    return [p.lower() for p in tier["want"]] if tier else []


def closure_ids(mod_folder, folded):
    """The tier ids `run()` composes after the mod: always for a composed (folded) mod; for an ordinary mod only when
    its own tier opts in with `"modcheck_closure": True` (a soft dependency the suite needs loaded, e.g. GizkaStowaway's
    gizka creature in SWBestiary -- GIZKA_STOWAWAY_UNMEASURED_ROWS_1). Other tiers named after a mod stay unused here."""
    if folded:
        return tier_package_ids(mod_folder)
    sys.path.insert(0, _UTILS)
    try:
        import modset_builder
        tier = modset_builder.TIERS.get(mod_folder.lower())
    except Exception:     # noqa: BLE001
        return []
    return [p.lower() for p in tier["want"]] if tier and tier.get("modcheck_closure") is True else []


def composed_ids(mod_folder):
    """The packageIds `run()` composes for one mod, in its order: hard dependencies, the mod's own (its composed mod's
    when folded), then its tier closure."""
    mod_dir = find_mod_dir(mod_folder)
    folded = composed_into(mod_folder)
    out = list(mod_dependency_ids(mod_dir))
    own = folded[1] if folded else mod_package_id(mod_dir)
    if own not in out:
        out.append(own)
    out.extend(t for t in closure_ids(mod_folder, folded) if t not in out)
    return with_own_dependencies(out)


def composed_target_dependency_ids(pid, root=None):
    """The hard dependencies the DEPLOYED composed mod declares: the union of its folded sources' About dependencies,
    minus the retired (folded / absorbed) ids and its own -- what `union_about` writes into the deployed About.xml.
    `[]` when `pid` is not the composed mod. The composed mod has no src folder of its name, so reading
    one About.xml left Baroque Biomes' hard dependency mandrake.rm.luminouspigment out of every folded biome's list."""
    root = root or ROOT
    src = os.path.join(root, "src")
    sys.path.insert(0, _UTILS)
    import biomes_compose
    try:
        manifest = biomes_compose.load_manifest(src)
        if not manifest or manifest["about"]["packageId"].lower() != pid:
            return []
        retired = set(biomes_compose.folded_ids(src)) | {pid}
        out = []
        for e in biomes_compose.composed_entries(manifest):
            for d in mod_dependency_ids(os.path.join(src, biomes_compose.TIER_DIR, e["source"])):
                if d not in retired and d not in out:
                    out.append(d)
        return out
    except (OSError, RuntimeError, KeyError):
        return []


def folded_id_map(root=None):
    """-> {folded packageId (lower): composed target packageId (lower)} for every joined mod, or `{}` when no manifest
    exists (e.g. a selftest with a synthetic src root)."""
    src = os.path.join(root or ROOT, "src")
    if _UTILS not in sys.path:
        sys.path.insert(0, _UTILS)
    import biomes_compose
    try:
        return {k.lower(): v.lower() for k, v in biomes_compose.folded_ids(src).items()}
    except Exception:     # noqa: BLE001 - a broken manifest must not hide an ordinary mod
        return {}


def with_own_dependencies(ids):
    """`ids` with every folded packageId rewritten to its composed target (`folded_id_map`) and the hard dependencies
    of every mod of OURS in it inserted before it, transitively. A tier closure member brings its own dependencies:
    2026-11-06 a Pyrelands job's closure deployed UtinniPatches without the mandrake.rm.weathersuite it hard-depends
    on, RUT_Umbra's PerpetualAuroraExtension went missing, the launch gate refused every later job on the kept game
    and braked the Steve lane (STEVE_LANE_UNSTICK_BRAKED_UNOWNED_D283). Rewriting folded ids to their composed target
    keeps a folded member's standalone id out of ModsConfig alongside the composed mod (2026-12-25, LeaningScrub job
    J20261225T152146Z-4794d6.a1 on Steve3: mandrake.rm.creaturebehaviors loaded a stale standalone DLL ahead of
    RimMandrake.Biomes and hid RM_GaitExtension, HARNESS_REPAIR_CAUSE_42EFEB57)."""
    have = src_mods_by_id()
    folded = folded_id_map()
    out = []

    def add(pid, seen):
        pid = folded.get(pid.lower(), pid.lower())
        if pid in out or pid in seen:
            return
        name = have.get(pid)
        if name:
            try:
                deps = mod_dependency_ids(find_mod_dir(name))
            except (RuntimeError, OSError):   # the compose target has no src folder of its name
                deps = composed_target_dependency_ids(pid)
            for d in deps:
                add(d, seen | {pid})
        if pid not in out:
            out.append(pid)

    for pid in ids:
        add(pid, set())
    return out


def src_mods_by_id(root=None):
    """{packageId (lower): deployable name} for every mod under src/: a standalone mod by its folder name, a folded
    source and the composed mod itself by the compose target (e.g. RimMandrake.Biomes, deployed by `--compose`).
    A folder whose About.xml will not read is left out (it cannot be deployed either)."""
    root = root or ROOT
    src = os.path.join(root, "src")
    sys.path.insert(0, _UTILS)
    import biomes_compose
    manifest = biomes_compose.load_manifest(src)
    folded = biomes_compose.folded_sources(src)
    out = {}
    if manifest:
        out[manifest["about"]["packageId"].lower()] = manifest["target"]
    for tier in ("RimMandrake", "RimStarWars", "RimUtinni"):
        d = os.path.join(src, tier)
        if not os.path.isdir(d):
            continue
        for n in sorted(os.listdir(d)):
            if not os.path.isfile(os.path.join(d, n, "About", "About.xml")):
                continue
            try:
                pid = mod_package_id(os.path.join(d, n))
            except (OSError, RuntimeError):
                continue
            out.setdefault(pid, folded[n][0] if n in folded else n)
    return out


def deploy_closure(mod_folder, root=None):
    """RELAPSE_STEVE_FIX_DIED_TWICE: the deployable names of OUR mods that the composed list names besides the mod
    itself (its composed target when folded), in composed order. `run()` composes a mod's hard dependencies and tier
    closure into ModsConfig, and RimWorld drops an id whose folder is not in the game's Mods directory; deploying only
    the mod left any of our dependencies that nobody had deployed there out of the load (2026-11-04: TerminalBiomes jobs
    J20261104T143941Z-f42090 and J20261104T144746Z-3c7909 ended INVALID/HARNESS stale_load, `not loaded:
    mandrake.rm.luminouspigment`, and braked the Steve lane for hours), and tested the rest against whatever stale copy
    was there. Donor and Ludeon ids are not ours and are left to the host."""
    have = src_mods_by_id(root)
    folded = composed_into(mod_folder)
    me = have.get(folded[1]) if folded else mod_folder
    out = []
    for pid in composed_ids(mod_folder):
        n = have.get(pid)
        if n and n != me and n not in out:
            out.append(n)
    return out


def deploy_args_for(mod_folder, root=None):
    """The deploy_custom_mods.py flags that put a mod AND its deploy_closure in the game: a folded mod (or any
    closure member that is the composed target) is one `--compose biomes`, the ordinary ones ride with `--with`;
    otherwise every one is a `--mod`."""
    folded = composed_into(mod_folder)
    extra = deploy_closure(mod_folder, root)
    sys.path.insert(0, _UTILS)
    import biomes_compose
    m = biomes_compose.load_manifest(os.path.join(root or ROOT, "src"))
    target = m["target"] if m else None
    ordinary = [n for n in ([] if folded else [mod_folder]) + extra if n != target]
    if folded or (target is not None and target in extra):
        return ["--compose", "biomes"] + [a for n in ordinary for a in ("--with", n)]
    return [a for n in ordinary for a in ("--mod", n)]


def stamp_list_version(xml):
    """-> xml whose <version> is the version of the game that reads the list (modset_builder.game_version) when its
    major.minor differs, or is added when absent; unchanged when that version cannot be read. RimWorld resets a list of
    another major.minor to Core alone: Steve1 (1.7.5028) at 8:50 AM PST 2026-12-04 read the MINIMAL list's 1.6.4871 stamp,
    logged "Mods config data is from version 1.6.4871 rev590 while we are running 1.7.5028 rev893. Resetting." and came up
    with no bridge (RIMMANDRAKE_PLAN_CUTOVER_ALL_GAMES_TO_ONE_SEVEN_HE_SEES_NO_NEED_FOR_ONE_SIX)."""
    import re
    sys.path.insert(0, _UTILS)
    import modset_builder as MB
    have = MB.game_version()
    if not have or MB._major_minor(have) is None:
        return xml
    m = re.search(r"<version>([^<]*)</version>", xml)
    if m:
        return xml if MB._major_minor(m.group(1)) == MB._major_minor(have) else xml[:m.start(1)] + have + xml[m.end(1):]
    return re.sub(r"(\s*)<activeMods>", lambda g: "%s<version>%s</version>%s<activeMods>" % (g.group(1), have, g.group(1)),
                  xml, count=1)


def compose_test_list(package_ids, config_path=None, zoom_installed=None, install_dir=None):
    """Append `package_ids` (the mods under test) to the live ModsConfig's
    <activeMods>, after `modlist_swap.py --minimal --apply` has made MINIMAL
    live. Appending at the END is deliberate: our mods patch/extend the
    mechanism list, never the other way round, so they load after all of it
    (rimworld-start-prep: a patch belongs after what it patches). Ids already
    present are not duplicated. Runs `every_list_mods.ensure` on the composed
    list so it matches what `game_instance.launch` and `rw_game.sh` load (e.g.
    `mandrake.rm.southdrawsfront` when installed and Harmony is active, and no
    retired mod). ⚠️ ModsConfig names the NEXT load only -- an id whose mod
    folder is not deployed is silently dropped by RimWorld, so `run()` deploys
    before composing."""
    import re
    if _UTILS not in sys.path:
        sys.path.insert(0, _UTILS)
    if config_path is None:
        from game_paths import MODS_CONFIG
        config_path = MODS_CONFIG
    MODS_CONFIG = config_path
    with open(MODS_CONFIG, encoding="utf-8") as f:
        xml = f.read()
    # Compare case-blind so a list never gains the same mod twice (MODCHECK_DONOR_ENVIRONMENTS_1), and WRITE lowercase:
    # RimWorld's IsActive is case-sensitive on the file's ids, so a capitalised entry loads yet reads inactive
    # (MINIMALLIST_FIX_OUTERRIMCORE_CTOR_NRE; zoom_guard.lower_text)
    live = {p.strip().lower() for p in re.findall(r"<li>([^<]+)</li>", xml)}
    folded = folded_id_map()
    targets_present = {p for p in (live | {x.lower() for x in package_ids}) if p in set(folded.values())}
    drop_folded = {p for p, t in folded.items() if t in targets_present}
    add = []
    for p in package_ids:
        pl = folded[p.lower()] if p.lower() in drop_folded else p.lower()
        if pl not in live:
            live.add(pl)
            add.append(pl)
    live -= drop_folded
    import zoom_guard
    if not zoom_guard.has_zoom(list(live) + add):
        # STEVE_STALE_LOAD_DIAGNOSE_CAMERA_MOD_GONE: name the zoom mod only when its folder is on THIS host. RimWorld
        # drops an id with no folder, so an unconditional add made the run's own list fail its load check (SteveDesktop
        # job J20261104T074700Z-42d8eb, INVALID stale_load `not loaded: ray1203.simplecamerasetting`; the folder
        # reached Steve's Mods two minutes later). The owner's zoom rule is for lists where he sits; a host without
        # the mod still tests, and says so.
        have = zoom_guard.zoom_installed() if zoom_installed is None else (
            zoom_installed() if callable(zoom_installed) else zoom_installed)
        if have:
            add.insert(0, zoom_guard.ZOOM)      # the guard for a list that arrives without any zoom mod
        else:
            print("modcheck: %s is not installed on this host; composing without a zoom mod" % zoom_guard.ZOOM,
                  flush=True)
    fixed = stamp_list_version(zoom_guard.lower_text(xml))
    if drop_folded:
        m = re.search(r"<activeMods>.*?</activeMods>", fixed, re.S)
        if m:
            block = m.group(0)
            for p in sorted(drop_folded):
                block = re.sub(r"[ \t]*<li>\s*%s\s*</li>[ \t]*(?:\r?\n)?" % re.escape(p), "", block, flags=re.I)
            fixed = fixed[:m.start()] + block + fixed[m.end():]
    if add or fixed != xml:
        lis = "".join("    <li>%s</li>\n" % p for p in add)
        xml = fixed.replace("</activeMods>", lis + "  </activeMods>")
        tmp = MODS_CONFIG + ".modcheck.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(xml)
        os.replace(tmp, MODS_CONFIG)
    # HARNESS_REPAIR_CAUSE_3A38C661_4: every game launch runs every_list_mods.ensure (adds South Draws Front when
    # installed and Harmony is active; drops retired mods). Without this step, a composed list lacked
    # mandrake.rm.southdrawsfront while the game loaded it, so verify_loaded_list refused every run stale_load
    # (`loaded but not composed: mandrake.rm.southdrawsfront`) and no restart could clear it.
    import every_list_mods
    if install_dir is None:
        import game_paths
        install_dir = game_paths.GAME_DIR
    every_list_mods.ensure(MODS_CONFIG, install_dir)
    # read back -- ModsConfig is the instrument for the NEXT load
    with open(MODS_CONFIG, encoding="utf-8") as f:
        now = {p.strip().lower() for p in re.findall(r"<li>([^<]+)</li>", f.read())}
    missing = [p for p in package_ids
               if (folded[p.lower()] if p.lower() in drop_folded else p.lower()) not in now]
    if missing:
        raise RuntimeError("compose_test_list read-back missing %s" % missing)
    return add


def swap_to_test_list(package_ids=()):
    """MINIMAL + the mod(s) under test: `modlist_swap.py --minimal --apply`
    (which keeps a copy of the list it replaces), then `compose_test_list` appends the mods
    under test. With no `package_ids` this is the plain minimal swap."""
    r = _run_modlist_swap("--minimal", "--apply")
    if r.returncode != 0:
        raise RuntimeError("modlist_swap.py --minimal --apply FAILED: %s"
                           % (r.stdout + r.stderr).strip())
    if package_ids:
        compose_test_list(list(package_ids))
    return r


def northstar_for(mod):
    """`(walk_path, parsed_north_star)` for `mod`, or `(None, None)` when it has
    no validation walk at all. A mod with a walk but no `## north star` section
    parses to `present=False`, which binds nothing -- the per-mod rollout the
    owner ruled for on 2026-09-15 means an untouched mod must stay untouched."""
    import northstar  # noqa: E402
    walk = northstar.find_walk(ROOT, mod)
    if not walk:
        return None, None
    return walk, northstar.parse(walk)


def visual_floor(suite, ns):
    """Answer the VISUAL floor for one mod, offline, before its run.

    Returns `{"bar", "uncovered", "orphans"}`. A DRAFT or absent section yields
    an empty bar and therefore no findings: `northstar.bar_for`'s rule, restated
    here because this is the only place a run can be refused over appearance.

    `orphans` is checked against must-show AND cannot-show ids, because a
    component legitimately claims a cannot-show line -- photographing the defect
    he would reject is exactly how that line gets tested.
    """
    import floor       # noqa: E402
    import northstar   # noqa: E402
    if not ns or ns["state"] != northstar.VALIDATED:
        return {"bar": [], "uncovered": [], "orphans": []}
    bar = list(ns["must_show"])
    declared = bar + list(ns["cannot_show"])
    components = suite.components_declared()
    return {"bar": bar,
            "uncovered": floor.uncovered_shows(bar, components),
            "orphans": floor.orphan_shows(declared, components)}


def refusal(fl, targeted=False):
    """The one-line reason this mod cannot be run, or "" if it can.

    An uncovered must-show line is as fatal as an uncovered Mod Settings toggle
    (spec §3): the mod's stated experience has no test. An orphaned `shows=` is
    a lint error for the same reason a patch that matches nothing is -- it
    claims to cover something that does not exist.

    `targeted`: a run of chosen chains, rows or an item. An uncovered line does
    not refuse it: it tests what is built, never writes the full-suite status
    entry and never greens the mod, so the line stays fatal where it decides,
    the full run. Refusing it froze every check of FlowWorks once its walk gained
    lines for bars still being built (82e59b2d76; testq-sweep.service failed,
    RIMMANDRAKE_RUN_TARGETED_CHECKS_PAST_UNBUILT_MUST_SHOW_LINES). An orphan
    still refuses every run.
    """
    parts = []
    if fl["uncovered"] and not targeted:
        parts.append("validated must-show lines no component claims: %s"
                     % ", ".join(fl["uncovered"]))
    if fl["orphans"]:
        parts.append("`shows=` ids absent from the validated checklist: %s"
                     % ", ".join(fl["orphans"]))
    return "; ".join(parts)


def apply_judgement(summary, must_show_text, cannot_show_text=None,
                    judge_runner=None, kinds=None):
    """Grade the run's screenshots and fold the result into `all_green`.

    Before this existed, `all_green` was the state assertions alone, so a mod
    whose state was right and whose appearance was absent went GREEN -- the pit.
    Both halves are now required, and neither can stand in for the other.

    A run where no component claims anything judges nothing, `visual_all_green`
    is trivially true, and `all_green` is untouched: pre-2026-09-15 behaviour for
    every mod he has not validated.
    """
    import judge  # noqa: E402
    visual = judge.judge_run(summary, must_show_text or {}, cannot_show_text or {},
                             cwd=ROOT, runner=judge_runner, kinds=kinds)
    summary["visual"] = visual
    summary["visual_all_green"] = judge.visual_all_green(visual)
    summary["state_all_green"] = summary["all_green"]
    summary["all_green"] = bool(summary["all_green"] and
                                summary["visual_all_green"])
    return summary


FIXTURE_LEDGER = os.path.join(SHEET_DIR, "fixtures.json")


def load_fixtures(ticks, path=None):
    """Pawn ids earlier runs spawned and tore down on THIS game. Thing ids restart with every new game,
    so a clock that went BACKWARDS means a new game and the ledger is discarded rather than risk an old
    id exempting a real colonist."""
    path = path or FIXTURE_LEDGER
    try:
        with open(path) as f:
            d = json.load(f)
    except (OSError, ValueError):
        return set()
    if ticks is None or d.get("tick") is None or ticks < d["tick"]:
        return set()
    return set(d.get("ids", []))


def save_fixtures(ids, ticks, path=None):
    path = path or FIXTURE_LEDGER
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump({"tick": ticks, "ids": sorted(ids)}, f)
    os.replace(tmp, path)


def _default_anchor(session):
    """MEASURED live 2026-09-12: a fixed guess (originally (500, 500)) was
    out of bounds on a 174x174 quicktest map and `get_cell_info` raising a
    bare `KeyError` on that made it look like an unrelated bug. Map centre
    is always in-bounds regardless of quicktest size; ask the map rather
    than guess a constant."""
    r = session.call("jawa/map_info")
    if not r.get("success"):
        return 100, 100   # last-resort fallback if map_info itself fails
    return r.get("sizeX", 200) // 2, r.get("sizeZ", 200) // 2


# A hold that raised THIS (rimbridge_client's socket timeout, or its DeadlineError) may mean the game stopped answering:
# run_suite re-asks the canary before spending another chain on it (HARNESS_REPAIR_CAUSE_0CA2BE29).
BRIDGE_TIMEOUT = re.compile(r"timed out after [\d.]+s waiting for the bridge|\bDeadlineError\b")


def _hold_site(session, tx, expected_ids):
    """MODCHECK_SITE_FIX_MECHS_WAKE_MID_RUN: a live run WITHOUT --situational (both FlowWorks runs of 2026-10-24) built
    no Watch, so prepare_bland_map never ran: the storyteller stayed on and nothing swept hostiles, mechs, wildlife or
    threat structures between chains; a Pikeman+Scyther that arrived at tick 4801 shot the colony and voided 21 rows.
    The Watch's own bland-map recipe, without its budget or detector. Returns the receipt (BlandReport.as_dict)."""
    import helpers as _H  # noqa: E402
    import testenv_guards as _TG  # noqa: E402
    try:
        # An earlier chain's spawned raider is a fixture (its corpse is litter, never contamination) but a LIVE one
        # left behind is a threat to this chain: remove every hostile first, by vanish, before the fixture-aware recipe.
        pre = _H.kill_hostiles(session, ())
        # HARNESS_REPAIR_CAUSE_3EA971C0: a fresh map hides fleshbeasts/wildlife the listing cannot see until the map is
        # unfogged (r7, TESTENV_FLESHBEAST_HARDEN_FREED_BY_UNFOG); they arrived mid-row (Bulbfreak 7948 + its Divide
        # brood, 2026-11-24). Release them HERE and vanish them (hostile-only: fixtures stay); prepare_bland_map's
        # kill_wildlife then takes released animals. The same guard test_site_saves.clean_map runs on a site save.
        fog = _TG.clear_map_fog(session, sweep=lambda: _H.kill_hostiles(session, ()))
        rep = _H.prepare_bland_map(session, tx, sorted(expected_ids), kill=True, resurrect=False)
    except Exception as e:     # noqa: BLE001 - a hold that could not run is a reason, never a crash
        return {"bland": False, "problems": ["site hold raised %s: %s" % (type(e).__name__, e)],
                "bridge_timeout": bool(BRIDGE_TIMEOUT.search("%s: %s" % (type(e).__name__, e)))}
    out = rep.as_dict()
    fog_step = {"name": "clear_map_fog", "acted": len(fog.get("releasedByUnfog") or []),
                "verified": bool(fog.get("verified")), "residue": list(fog.get("hostilesAfter") or []), "evidence": fog}
    out["steps"] = [pre.as_dict(), fog_step] + list(out.get("steps") or [])
    if not fog.get("verified"):
        out["problems"] = list(out.get("problems") or []) + ["map unfog: %s" % fog.get("error")]
        out["bland"] = False
    return out


DEAD_PROBLEM = "dead colonists:"      # helpers.assert_bland's own words
START_MAP_TIMEOUT_S = 280.0 + time_budget.BRIDGE_CALL_S   # start_debug_game_ready (timeoutMs 280000): its own wait, then one call limit


def reload_spoiled_site(hold, dead_before, reload):
    """-> (hold, note). A colonist that an EARLIER chain of this run killed spoils the site for every later chain
    (Pyrelands Human75828, 2026-11-24). When such deaths are the ONLY problems of `hold`, reload() is called once and its
    fresh hold reading is returned; every other hold comes back as it is, with note None. `dead_before`: the colonist ids
    that this run did not kill (dead at its first hold) or that a reload did not bring back. A reload that raises leaves
    the hold not quiet and names the cause. Contract: acceptance_site_reload.py."""
    problems, dead = hold.get("problems") or [], hold.get("dead") or []
    if (not problems or not dead or set(dead) & set(dead_before)
            or not all(str(p).startswith(DEAD_PROBLEM) for p in problems)):
        return hold, None
    try:
        fresh = reload()
    except Exception as e:     # noqa: BLE001 - a reload that could not run is a reason, never a clean site
        why = "site reload raised %s: %s" % (type(e).__name__, e)
        return (dict(hold, bland=False, problems=list(problems) + [why], bridge_timeout=bool(BRIDGE_TIMEOUT.search(why))),
                "an earlier chain killed %s; %s" % (dead, why))
    left = fresh.get("problems")
    return fresh, "an earlier chain killed %s; the site was reloaded and %s" % (
        dead, "is still not quiet: %s" % "; ".join(str(p) for p in left) if left else "is quiet")


def _load_site_again(session):
    """Put the run's site back: the registered site save that made the current map, or, for a map that no registered save
    made, a fresh debug map (what ensure_playing_map starts a run on). -> what was loaded; raises when it cannot say."""
    import test_site_saves as T  # noqa: E402
    mi = session.call("jawa/map_info") or {}
    if mi.get("success") is False or mi.get("tile") is None:
        raise RuntimeError("cannot read which site the map is: %s" % str(mi.get("message") or mi)[:160])
    site = T.registered_site(mi)
    if site:
        return "save %s" % T.reload_registered(session, site)
    menu = T._to_main_menu(session.call, time.sleep)
    if menu:
        raise RuntimeError(menu)
    # A start outlasts the session's 30 s call, and a lost reply leaves every later mutating call refused as INDETERMINATE.
    rb = getattr(session, "_rb", None)
    full = getattr(rb, "timeout", None)
    if rb is not None:
        rb._set_call_timeout(START_MAP_TIMEOUT_S)
    try:
        r = session.call("rimworld/start_debug_game_ready", readiness="playable", pauseIfNeeded=True, timeoutMs=280000) or {}
    finally:
        if rb is not None:
            rb._set_call_timeout(full)
    if r.get("success") is False:
        raise RuntimeError("start_debug_game_ready refused: %s" % str(r.get("message") or r)[:160])
    # the start answers while the map is still being made (live, J20261124T203948Z-2d68ea: "No current map", state
    # MapInitializing): what decides is a Playing map that answers. 420 s: the budget of every loader here (load_site)
    if T._wait(lambda: T._state(session.call) == "Playing"
               and (session.call("jawa/map_info") or {}).get("tile") is not None, 420, time.sleep) is None:
        raise RuntimeError("no Playing map within 420 s of start_debug_game_ready: %s" % str(r)[:160])
    mi = session.call("jawa/map_info") or {}
    return "fresh debug map, tile %s (no registered save made the old one)" % mi["tile"]


def _env_reset(session):
    """The hold's environment contract (focused_testing_plan_2026-10-25 §3.5; MODCHECK_HOLD_FIX_SITUATIONAL_ONLY_ROOF):
    before EVERY chain on every live path -- it used to run only under --situational, and run5's Crush deaths on the
    default path were roof collapses. Returns {step: "ok" | "refused: ..." | "raised ..."}: housekeeping, never a
    verdict, but each step's outcome is read from its reply and recorded in the chain's record.
      - Verse.Log stops writing after 1000 messages until ResetMessageCount (only called at data load), after which
        Player.log and jawa/drain_log are BLIND to every later error (MEASURED live 2026-10-03: log silent from 16:54,
        a spamming MCR logger). Reset before every chain -- and before the chain's mark_log -- so log checks keep seeing.
      - The quicktest map's biome is whatever tile the game picked (TheRot LIVE 2026-10-03), and its own ambient weather
        (the Sheen weathers) coated colonists with RM_SheenCoating mid-chain. Every chain starts under locked Clear; a
        chain that tests weather sets its own afterwards.
      - A previous chain's pad clean-up destroys walls but leaves their roofs, and the unsupported roof then COLLAPSES
        onto colonists mid-chain ("Roof collapse", Crush by nobody; LIVE 2026-10-03: lash, fire, vents chains). Every
        chain starts with no roof anywhere; a chain that needs one builds it itself (make_empty_room).
      - Gas left by a previous chain (a suush's ToxGas, a vent) poisons the next chain's colonists (ToxicBuildup).
        Alpha Biomes' AB_MycoticSpores is a Gas THING, not a GasGrid gas: jawa/set_gas refuses its name (MEASURED
        2026-10-04: 'Bad gasType'); destroy_batch Gas removes it (pawns never touched)."""
    out = {}

    def step(key, tool, **kw):
        try:
            r = session.call(tool, **kw)
        except Exception as e:     # noqa: BLE001 - housekeeping, never a verdict; the outcome is recorded
            out[key] = "raised %s: %s" % (type(e).__name__, str(e)[:120])
            return None
        out[key] = ("refused: %s" % str((r or {}).get("error") or r)[:120]
                    if isinstance(r, dict) and r.get("success") is False else "ok")
        return r

    step("log_reset", "jawa/static_call", type="Verse.Log", method="ResetMessageCount")
    step("weather", "jawa/weather_set", weather="Clear", lockWeather=True)
    mi = step("map_info", "jawa/map_info") or {}
    sx = int(mi.get("sizeX", 250))
    sz = int(mi.get("sizeZ", mi.get("sizeX", 250)))
    step("unroof", "jawa/set_roof_batch", ops="None:0,0,%d,%d" % (sx, sz), refresh=False)
    for gas in ("ToxGas", "BlindSmoke", "RotStink", "DeadlifeDust"):
        step("gas_" + gas, "jawa/set_gas", action="clear", rect="0,0,%d,%d" % (sx, sz), gasType=gas)
    step("gas_things", "jawa/destroy_batch", rects="0,0,%d,%d" % (sx, sz), categories="Gas")
    return out


def run_suite(suite, session, debug=False, anchor=None, mod=None,
              judge_runner=None, situational=False, policy="abort", bland_world=False, retile=False,
              hold_site=False, floor_suite=None, scope=None, canary=False, validity=False, gate=None,
              targeted=False):
    """Run every chain in `suite` against an open `session`. Returns
    `{"chains": [...], "all_green": bool}`. Never raises on a component
    failure -- that is exactly what `suite.py`'s `component()` already
    swallows; this only raises if a CHAIN function itself blows up before
    entering any `with t.component()` (a genuine script bug, not a game
    result), which the caller should treat as RED and stop, per spec's own
    silence on that case being anything but a bug.

    `anchor`: (x, z) to build the test area around. Defaults to the current
    map's centre (queried live) rather than a hardcoded guess -- see
    `_default_anchor`.

    `situational`: wrap every chain in a `watch.Watch` (bland map, python-enforced tick budget, a detector
    sweep every chunk, evidence + screenshot on any surprise). OFF by default until the abort-only pilot has
    run live; `policy` is 'abort' (a surprise ends the component UNMEASURED) or 'record' (diagnostics).
    A chain whose map cannot be made bland records every component UNMEASURED, never FAIL against the mod.

    `mod`: the mod's folder name. Supplying it brings in the VISUAL half -- the
    floor is checked before any chain runs (an uncovered validated must-show
    line returns `refused` and drives nothing), and the judge grades the
    screenshots at the end. ⚠️ Omitting it gives a state-only verdict, which is
    exactly the hole the pit fell through; `run()` always passes it, and the one
    live Pits run of 2026-09-12 bypassed `run()` to call this directly.

    `floor_suite`: a targeted run passes the mod's FULL suite here and the filtered one as `suite`: the visual floor is
    a property of the whole suite (a subset would leave must-show lines uncovered and refuse every targeted run).

    `scope`: targeting.resolve()'s per-chain scope. A `prefix` chain stops after its last requested row
    (suite.StopAfter: the chain unwinds through its own teardown, no later raw call runs) and its catalogue tail is
    recorded NOT_RUN (execution "not_run"), which neither reddens nor greens the run.

    Every chain records `phase_s` {hold, body, teardown} (monotonic seconds) and `env_reset` (_env_reset's receipt).

    `gate`: a modcheck.gate.Gate (run() builds one). Before each chain it decides run / skip / would_skip from the
    chain's manifest; a skipped chain is filled from its record (freshness reused@<file>, never fresh_green) and every
    chain carries `gate` {action, key, why, record}; summary["gate"] counts them.
    """
    from suite import TestContext, StopAfter, Component, NOT_RUN  # noqa: E402  (modcheck package, same dir)
    walk, ns = northstar_for(mod) if mod else (None, None)
    if mod:
        fl = visual_floor(floor_suite or suite, ns)
        why = refusal(fl, targeted=targeted)
        if why:
            return {"chains": [], "all_green": False, "findings": [],
                    "refused": why, "visual": [], "visual_all_green": False,
                    "state_all_green": False, "walk": walk, "bar": fl["bar"]}
    anchor_given = anchor
    if anchor is None:
        anchor = _default_anchor(session)
    findings = []
    chains_out = []
    if situational and anchor_given is None:
        # MEASURED 2026-10-01: the map centre is where the colony spawns; an explosion test there killed
        # two starting colonists. Pick the point farthest from every colonist instead.
        try:
            import helpers as _H  # noqa: E402
            ax, az, dist = _H.safe_anchor(session, margin=int(getattr(suite, "anchor_margin", 20)))
            if dist >= 0:
                anchor = (ax, az)
        except Exception:     # noqa: BLE001 - keep the centre rather than fail the run over a heuristic
            pass
    watch_dir = os.path.join(SHEET_DIR, "surprises", time.strftime("%Y%m%dT%H%M%S"))
    fixtures = set()      # pawns spawned and later torn down (this run, plus earlier runs on this game):
    #                       their corpses are the harness's own litter, never contamination
    # MODCHECK_SITE_FIX_MECHS_WAKE_MID_RUN: without --situational no Watch exists, so nothing held the site quiet (see
    # _hold_site). `hold_site` (set by run(), the live path) gives that run the same bland map before every chain.
    hold = bool(hold_site) and not situational and getattr(suite, "hold_site", True)
    if situational or hold:
        try:
            import clockgate  # noqa: E402
            fixtures = load_fixtures(clockgate.read_ticks(session))
        except Exception:     # noqa: BLE001 - no clock: start with none, never guess
            fixtures = set()
    world_before = None
    if bland_world:
        # Re-establish AND prove the featureless world before this suite (no game relaunch): hostiles, wildlife,
        # corpses, fires, queued incidents, injuries and hunger left by the previous suite or hazard job are removed
        # and read back. A world that cannot be made bland records every chain UNMEASURED, never FAIL.
        import bland_world as _BW  # noqa: E402
        world_before = _BW.reset(session, expected_ids=sorted(fixtures))
        suite_biome = getattr(suite, "biome", None) or (_BW.SUITE_BIOMES.get(mod) if retile else None)
        if suite_biome:
            # The suite's biome-keyed behaviour needs its biome on the map (the bland tile is Grasslands): re-tile for
            # the suite's duration, restored after the chains (and by the next reset() if this suite crashes).
            try:
                retile_rec = _BW.retile(session, suite_biome, getattr(suite, "tile_temperature", None) or _BW.SUITE_TEMPS.get(mod))
            except Exception as e:                              # noqa: BLE001
                retile_rec = {"error": "%s: %s" % (type(e).__name__, e)}
            world_before = dict(world_before or {}, retile=retile_rec)
        if getattr(suite, "water", False) or (retile and _BW.SUITE_WATER.get(mod)):
            # open water on the bland map (BELT_WATER_HARNESS_1); restored after the chains and by the next reset()
            try:
                world_before = dict(world_before or {}, pond=_BW.paint_pond(session))
            except Exception as e:                              # noqa: BLE001
                world_before = dict(world_before or {}, pond={"error": "%s: %s" % (type(e).__name__, e)})
    hold_tx = None
    hold_err = None
    hold_restore_err = None
    if hold:
        # One settings transaction for the whole suite (storyteller and random events off, wild spawner blocked),
        # restored after the last chain; the per-chain Watch opens its own, this path has none.
        import helpers as _H  # noqa: E402
        try:
            hold_tx = _H.SettingsTransaction(session)
            hold_tx.__enter__()
        except Exception as e:     # noqa: BLE001 - settings unreadable: every chain is UNMEASURED, never a crash
            hold_tx = None
            hold_err = "site hold could not open its settings transaction: %s: %s" % (type(e).__name__, e)
    dead_before = None    # colonists dead at this run's first readable hold (None = none read yet): reload_spoiled_site
    declared = set()      # fixture ids TestContext declared to clockgate WITHOUT a watch: withdrawn after the suite
    # CANARY (focused_testing_plan option B, `run --canary`): a vanilla-only probe before the first chain; red -> every
    # selected LIVE chain records one UNMEASURED/invalid HARNESS row and its body does not run (modcheck/validity.py);
    # offline chains (suite.offline_chains) still run.
    canary_res = None
    # the CURRENT run manifests modcheck.reuse compares against are cached per process: recompute them for every suite
    # run (validation.py imports the package module, the runner the bare one -- both caches)
    for _rn in ("reuse", "modcheck.reuse"):
        _rm = sys.modules.get(_rn)
        if _rm is not None and hasattr(_rm, "_CURRENT"):
            _rm._CURRENT.clear()
    if canary:
        import validity as _V  # noqa: E402
        canary_res = _V.canary(session, anchor)
        print("[modcheck] canary %s: %s" % ("GREEN" if canary_res["ok"] else "RED",
                                             "; ".join(canary_res["problems"] or canary_res["steps"])[:300]),
              file=sys.stderr, flush=True)
    try:
        for name, fn in suite.chains:
            if canary_res is not None and not canary_res["ok"] and name not in getattr(suite, "offline_chains", ()):
                import validity as _V  # noqa: E402 - an offline chain touches no game: a red canary does not void it
                chains_out.append({"name": name, "components": [_V.canary_component(canary_res).as_dict()],
                                   "situational": None, "modal_check": None, "site_hold": None, "env_reset": None,
                                   "phase_s": {"hold": 0.0, "body": 0.0, "teardown": 0.0}})
                continue
            _raid = chain_paused(mod or suite.name, name)
            if _raid:
                print("[modcheck] chain %s NOT RUN: %s" % (name, _raid), file=sys.stderr, flush=True)
                chains_out.append({"name": name, "components": [raid_component(_raid).as_dict()],
                                   "situational": None, "modal_check": None, "site_hold": None, "env_reset": None,
                                   "phase_s": {"hold": 0.0, "body": 0.0, "teardown": 0.0}})
                continue
            _gd = None
            if gate is not None:
                import gate as _G  # noqa: E402
                _gd = gate.decide(name, fn, (scope or {}).get(name))
                if _gd["action"] == _G.SKIP:
                    reused = gate.reused_chain(name, _gd)
                    if reused is not None:
                        print("[modcheck] chain %s SKIPPED: %s" % (name, _gd["why"]), file=sys.stderr, flush=True)
                        chains_out.append(reused)
                        continue
                    _gd = dict(_gd, action=_G.RUN, why="record unreadable, ran: " + _gd["why"])
            # One progress line per chain (MODCHECK_RUN_DIAGNOSE_TICK_ONE_STALL, LIVE 2026-10-24): the row lines in the
            # log come from inside a chain, so an offline chain sitting minutes in a subprocess (rivers_switch_flips ->
            # the C# SelfTest, ~9 min) read as a game stalled at tick 1. Name the running chain on stderr.
            _chain_t0 = time.time()
            _m0 = time.monotonic()
            _m_body = None    # set when the chain body starts; a held-back chain has no body
            _env = None
            print("[modcheck] chain %s START %s" % (name, time.strftime("%H:%M:%SZ", time.gmtime())),
                  file=sys.stderr, flush=True)
            watch = None
            _modal = None
            _hold = (_hold_site(session, hold_tx, fixtures) if hold_tx is not None
                     else {"bland": False, "problems": [hold_err]} if hold_err else None)
            _reload = None
            if _hold is not None and dead_before is not None and not bland_world:
                _loaded = []

                def _again():
                    _loaded.append(_load_site_again(session))
                    # another game now: the old game's fixture ids could exempt a real pawn of this one
                    import clockgate as _CG  # noqa: E402
                    for pid in declared:
                        _CG.withdraw_fixture(pid)
                    declared.clear()
                    fixtures.clear()
                    return _hold_site(session, hold_tx, fixtures)
                _dead = _hold.get("dead") or ()
                _hold, _why = reload_spoiled_site(_hold, dead_before, _again)
                if _why:
                    _reload = {"note": _why, "loaded": _loaded[0] if _loaded else None,
                               "s": round(time.monotonic() - _m0, 1)}
                    if _hold.get("problems"):      # what one reload did not bring back, a second one will not
                        dead_before |= set(_dead) | set(_hold.get("dead") or ())
                    elif anchor_given is None:
                        anchor = _default_anchor(session)
                    print("[modcheck] chain %s SITE RELOAD: %s (%s)" % (name, _why, _reload["loaded"]),
                          file=sys.stderr, flush=True)
            elif _hold is not None and isinstance(_hold.get("dead"), list):
                dead_before = set(_hold["dead"])
            if _hold is not None and _hold.get("bridge_timeout"):
                # HARNESS_REPAIR_CAUSE_0CA2BE29 (testq J20261031T195557Z-deb97a.a1): the canary was GREEN, then the game
                # stopped answering and EVERY chain's hold spent 30 s on a bridge timeout and filed a site_hold fault. A
                # hold that timed out on the bridge re-asks the canary: a dead game makes this chain and every later live
                # chain one canary-red HARNESS row (bodies and holds not run); a live game keeps the site_hold row below.
                import validity as _V  # noqa: E402
                _probe = _V.canary(session, anchor)
                if not _probe["ok"]:
                    canary_res = dict(_probe, problems=[
                        "the game stopped answering the bridge mid-run (chain %s's site hold: %s)"
                        % (name, "; ".join(str(p) for p in _hold["problems"])[:200])] + list(_probe["problems"]))
                    print("[modcheck] chain %s: game stopped answering after a site-hold timeout; canary RED: %s"
                          % (name, "; ".join(canary_res["problems"])[:300]), file=sys.stderr, flush=True)
                    if name not in getattr(suite, "offline_chains", ()):
                        chains_out.append({"name": name, "components": [_V.canary_component(canary_res).as_dict()],
                                           "situational": None, "modal_check": None, "site_hold": _hold,
                                           "site_reload": _reload, "env_reset": None,
                                           "phase_s": {"hold": round(time.monotonic() - _m0, 1), "body": 0.0,
                                                       "teardown": 0.0}})
                        continue
            if situational:
                # A force-pause dialog (the colony-naming dialog that surfaces mid-run, or a Mod Settings dialog a previous
                # chain left open) is a modal_open SURPRISE that aborts and TAINTS the chain. Close them before every chain.
                import run_identity as _RI  # noqa: E402
                _modal = _RI.modal_sweep(session.call)                 # records what was found (observatory S1)
            if situational or hold:
                _env = _env_reset(session)
            if situational:
                from watch import Watch  # noqa: E402
                cap_kw = ({"session_cap": suite.chain_caps[name]}
                          if name in getattr(suite, "chain_caps", {}) else {})
                watch = Watch(session, anchor, watch_dir, mod=mod or suite.name, chain=name, policy=policy,
                              expected_ids=sorted(fixtures), resurrect=True, **cap_kw)
                watch.__enter__()
            t = TestContext(session, anchor=anchor, debug=debug,
                            on_finding=findings.append, watch=watch)
            if name not in getattr(suite, "offline_chains", ()):
                # the camera on the anchor the chain builds around, after the site hold and before its clock (owner
                # 2026-12-07: "point the camera where the tests are"); a courtesy that changes no verdict (test_camera.py)
                import test_camera  # noqa: E402
                t._record(test_camera.point(session.call, anchor)[1], None)
            if validity and name not in getattr(suite, "offline_chains", ()):
                # the checks read the game: an offline chain's FAIL (XML, the C# SelfTest) is never voided by it
                import validity as _V  # noqa: E402
                t.validity_checks = _V.default_checks(fixtures)
            _sc = (scope or {}).get(name)
            if _sc and _sc.get("mode") == "prefix" and _sc.get("requested_rows"):
                t.stop_after = set(_sc["requested_rows"])
            _stopped = None
            t.mark_log()      # expect_log_contains reads only lines written after this point
            if watch is not None and not watch.bland:
                t.upstream_failed = True
                t.upstream_reason = ("could not establish a bland map -- not a verdict on the mod: %s"
                                     % "; ".join(watch.report.problems)[:300])
            if _hold is not None and _hold.get("problems"):
                t.upstream_failed = True
                t.upstream_reason = ("could not hold the site quiet -- not a verdict on the mod: %s"
                                     % "; ".join(str(p) for p in _hold["problems"])[:300])
            try:
                try:
                    if _hold is not None and _hold.get("problems"):
                        # The site could not be held quiet: do not run the chain's setup against verbs that now
                        # return None (it could raise outside any component and abort the run); one UNMEASURED row.
                        from suite import Component, UNMEASURED  # noqa: E402
                        comp = Component("<site hold, before any component>", None, False)
                        comp.verdict, comp.detail = UNMEASURED, t.upstream_reason
                        t.components.append(comp)
                    else:
                        _m_body = time.monotonic()
                        fn(t)
                except StopAfter as st:
                    # the last requested row has recorded: the rest of this chain is NOT_RUN (written below)
                    _stopped = str(st)
                except Exception as e:  # noqa: BLE001
                    # A check or a wait OUTSIDE any `with t.component()` (chain setup) used to kill the whole
                    # run on the first failure (Droidworks' salvage_on_death, MEASURED live 2026-10-01). A failed
                    # expectation or a detector abort there is a RESULT: record it as a component and go on.
                    # Any other exception is still a genuine script bug and still propagates.
                    from suite import Component, FAIL, UNMEASURED  # noqa: E402
                    surprise = getattr(e, "is_surprise_abort", False)
                    if not (surprise or type(e).__name__ == "ExpectationFailed"):
                        raise
                    comp = Component("<chain setup, outside any component>", None, False)
                    if surprise:
                        comp.verdict, comp.surprises = UNMEASURED, e.summary()
                        comp.detail = "%s: %s" % (e.kind, e)
                    elif str(e).startswith("UNMEASURED"):
                        # The script says it could not ASK (e.g. spawn_pawn returned no id): a harness gap, never a mod
                        # FAIL and never a finding -- same rule as inside a component (suite.Component.__exit__).
                        comp.verdict, comp.detail = UNMEASURED, "%s: %s" % (type(e).__name__, e)
                    else:
                        comp.verdict, comp.detail = FAIL, "%s: %s" % (type(e).__name__, e)
                        findings.append(comp)
                    t.components.append(comp)
                    t.upstream_failed = True
                if watch is not None and not t.upstream_failed:
                    watch.final()
            finally:
                _m_td = time.monotonic()
                fixtures.update(l["id"] for l in getattr(session, "litter", []) if l.get("kind") == "pawn")
                if watch is not None:
                    fixtures.update(watch.fixture_ids)
                else:
                    declared.update(t.fixture_ids)
                fixtures.update(t.fixture_ids)
                # MEASURED live 2026-09-12: a chain that raises during its own
                # SETUP (before any `with t.component()`) used to skip this
                # entirely -- the pit it had already spawned sat on the map
                # forever, and the NEXT run's read-backs got confused by a
                # stale pit/pawn from a run that technically failed. Build-up
                # and tear-down are absolute (spec 1b) even when the chain
                # itself is broken, not only when its components are.
                session.sweep()
                if watch is not None:
                    watch.__exit__(None, None, None)
            _m_end = time.monotonic()
            _m_b = _m_td if _m_body is None else _m_body
            _phase = {"hold": round(max(0.0, _m_b - _m0), 3), "body": round(max(0.0, _m_td - _m_b), 3),
                      "teardown": round(max(0.0, _m_end - _m_td), 3)}
            if _stopped is not None and _sc:
                done = {c.name for c in t.components}
                for r in _sc.get("skipped", ()):
                    if r not in done:
                        comp = Component(r, None, False)
                        comp.verdict, comp.execution = NOT_RUN, "not_run"
                        comp.detail = "not run: targeted prefix stopped after %s (catalogue row)" % _stopped
                        t.components.append(comp)
            print("[modcheck] chain %s END %.0fs %s hold=%.1fs body=%.1fs teardown=%.1fs" % (
                name, time.time() - _chain_t0,
                " ".join("%s=%d" % (v, sum(1 for c in t.components if str(c.verdict).startswith(v)))
                         for v in ("PASS", "FAIL", "UNMEASURED", "NOT_RUN")),
                _phase["hold"], _phase["body"], _phase["teardown"]), file=sys.stderr, flush=True)
            chains_out.append({"name": name,
                               "components": [c.as_dict() for c in t.components],
                               "situational": watch.summary() if watch is not None else None,
                               "modal_check": _modal,
                               "site_hold": _hold,
                               "site_reload": _reload,
                               "setup_records": list(getattr(t, "setup_records", None) or []),
                               "env_reset": _env,
                               "phase_s": _phase})
            if _gd is not None:
                import gate as _G  # noqa: E402
                chains_out[-1]["gate"] = _G.stamp(_gd)
    finally:
        try:
            if hold_tx is not None:
                hold_tx.__exit__(None, None, None)
        except Exception as e:     # noqa: BLE001 - recorded on the sheet (hold_restore_error), never a lost sheet
            # testq J20261026T152116Z-162d96: a 30 s bridge timeout left the client IndeterminateError, the restore's
            # first debug_settings call raised it, and 59 measured PASS rows died with the process. The rows stand; the
            # sheet says the game's settings were NOT restored, so a kept game is known to be dirty.
            hold_restore_err = "site hold settings restore raised %s: %s" % (type(e).__name__, e)
            print("[modcheck] HARNESS %s" % hold_restore_err, file=sys.stderr, flush=True)
        finally:
            if declared:
                import clockgate  # noqa: E402
                for pid in declared:
                    clockgate.withdraw_fixture(pid)
    if hold:
        try:
            import clockgate  # noqa: E402
            save_fixtures(fixtures, clockgate.read_ticks(session))
        except Exception:     # noqa: BLE001
            pass
    if situational:
        try:
            import run_identity as _RI  # noqa: E402
            modal_final = _RI.modal_sweep(session.call)            # a dialog still up after the LAST chain
        except Exception:     # noqa: BLE001
            modal_final = None
        try:
            import clockgate  # noqa: E402
            save_fixtures(fixtures, clockgate.read_ticks(session))
        except Exception:     # noqa: BLE001
            pass
    # a suite that recorded NO component at all measured nothing: never green (all() of nothing is True)
    all_comps = [c for chain in chains_out for c in chain["components"] if c.get("execution") != "not_run"]
    all_green = bool(all_comps) and all(c["verdict"] == "PASS" or
                                        (isinstance(c["verdict"], str) and c["verdict"].startswith("PASS"))
                                        for c in all_comps)
    # PROOF_SPOILED_RUNS_BUILD_NO_BLANKET_GREEN: a spoiled run (unknown/open blocking window, visitor gap on a
    # need/mood/job row, empty rows, DRAFT verdict, capped list, log blindness) never grades GREEN. Recorded on every
    # run; it vetoes all_green only under --situational (a non-situational run grades envelope_off, INDETERMINATE,
    # and keeps its old status until NORTHSTAR_SITUATIONAL_ROLLOUT_1 flips the default). The walk's DRAFT checklist
    # is status.verdict_for's, not repeated here.
    import spoil_gate as _SG  # noqa: E402
    acceptance = _SG.grade({"chains": chains_out}, situational=bool(situational))
    if situational and acceptance["overall"] != _SG.GREEN:
        all_green = False
    summary = {"chains": chains_out, "all_green": all_green,
               "findings": findings, "refused": "", "walk": walk, "acceptance": acceptance}
    if hold_restore_err:
        summary["hold_restore_error"] = hold_restore_err
    # option B fields: what was reused (never a fresh PASS), the canary, and the leads an invalid row kept
    import reuse as _RU  # noqa: E402
    summary["reuse"] = _RU.summarize(chains_out)
    # modcheck/metrics.py: which lane ran it, and which chains ran in the live slot although they need no game
    import socket as _so  # noqa: E402
    summary["host"] = _so.gethostname()
    _ran = {c["name"] for c in chains_out}
    summary["offline_chains"] = sorted(n for n in getattr(suite, "offline_chains", ()) if n in _ran)
    summary["fresh_green"] = all_green and not summary["reuse"]["reused"]
    summary["invalid"] = ["%s/%s" % (ch["name"], c["name"]) for ch in chains_out for c in ch["components"]
                          if c.get("validity") == "invalid"]
    summary["leads"] = [{"row": "%s/%s" % (ch["name"], c["name"]), "cause": c.get("suspected_cause"),
                         "confidence": c.get("cause_confidence"), "lead": c.get("lead")}
                        for ch in chains_out for c in ch["components"] if c.get("lead")]
    if gate is not None:
        import gate as _G  # noqa: E402
        summary["gate"] = dict(_G.summarize(chains_out), mode=gate.mode, purpose=gate.purpose)
    if canary_res is not None:
        summary["canary"] = canary_res
    if situational:
        summary["modal_check_final"] = modal_final
        # owner rule 2026-10-10 (contract.py): a second dimension beside the verdicts. Only DISRUPTED owes a redo;
        # CLEAN may carry recorded-and-removed visitors; INDETERMINATE means an observation failed.
        import contract as _C  # noqa: E402
        summary["run_validity"] = _C.worst(((ch.get("situational") or {}).get("runValidity") or {}).get("verdict")
                                           for ch in chains_out)
    if bland_world:
        try:
            after = _BW.assert_world(session, expected_ids=sorted(fixtures))
        except Exception as e:                                  # noqa: BLE001
            after = ["UNMEASURED: assert_world raised %r" % (e,)]
        try:
            after = list(after) + _BW.restore_tile(session, None)
        except Exception as e:                                  # noqa: BLE001
            after = list(after) + ["UNMEASURED: restore_tile raised %r" % (e,)]
        try:
            after = list(after) + _BW.restore_pond(session, None)
        except Exception as e:                                  # noqa: BLE001
            after = list(after) + ["UNMEASURED: restore_pond raised %r" % (e,)]
        summary["bland_world"] = {"before": world_before, "after_problems": after}
    if mod:
        import northstar  # noqa: E402
        must_text, cannot_text = (northstar.text_for(walk) if walk
                                  else ({}, {}))
        apply_judgement(summary, must_text, cannot_text,
                        judge_runner=judge_runner,
                        kinds=northstar.kinds_for(walk) if walk else {})
    return summary


def verify_seat(seat=None):
    """The seat a run's `rimflow verify` is written under, or None. rimflow's own order minus its role file: an explicit
    `--seat`, then RIMFLOW_SEAT, then AGENT_SEAT. Under Windows python.exe (detached or launched from WSL) none of
    the env vars arrive and rimflow refuses "cannot tell which seat" -- run() then still writes the run's record."""
    return seat or os.environ.get("RIMFLOW_SEAT") or os.environ.get("AGENT_SEAT") or None


def emit_verify(item_id, mod, config, result_summary, sheet_path, dry_run=False, seat=None):
    """Record the run on the ledger. With no resolvable seat (MODCHECK_VERIFY_FIX_SEAT_LOST_ON_WINDOWS,
    MODCHECK_SEAT_FIX_DETACHED_RUN_NO_RECORD) the verify is NOT attempted: returns {"seat": "UNKNOWN", "skipped":
    <the exact command to run by hand>} so the caller still writes the sheet, JSON and status record."""
    n_pass = sum(1 for chain in result_summary["chains"]
                for c in chain["components"] if c["verdict"] != "FAIL"
                and c["verdict"] != "UNMEASURED" and c.get("execution") != "not_run")
    n_total = sum(1 for chain in result_summary["chains"] for c in chain["components"]
                  if c.get("execution") != "not_run")
    # not green ONLY because rows could not look (UNMEASURED, no FAIL row, the screenshot judge not refusing): never a
    # failure of the work (LAUNCH_HELD_COLONIST_WARNING_1, live 2026-11-26: 3 UNMEASURED rows went on the ledger as
    # `fail`). Every other not-green stays `fail`: a refused screenshot or a spoil-gate veto over PASS rows did look.
    rows = [c for chain in result_summary["chains"] for c in chain["components"] if c.get("execution") != "not_run"]
    failed = any(c["verdict"] == "FAIL" for c in rows)
    unmeasured = any(str(c["verdict"]).startswith("UNMEASURED") for c in rows)
    could_not_look = unmeasured and not failed and result_summary.get("visual_all_green") is not False
    result = "pass" if result_summary["all_green"] else "partial" if could_not_look else "fail"
    args = ["verify", item_id, "--result", result, "--config", config,
            "--evidence", _wsl_path(sheet_path) if os.name == "nt" else sheet_path]
    if result == "partial":
        args += ["--outcome", "COULD NOT LOOK"]
    cmd = py_cmd(RIMFLOW_CLI, *args)
    who = verify_seat(seat)
    if not who:
        import shlex
        return {"seat": "UNKNOWN", "n_pass": n_pass, "n_total": n_total,
                "skipped": "python3 src/RimMandrake/rimflow/cli.py %s --seat <SEAT>" % shlex.join(args)}
    cmd += ["--seat", who]  # wsl.exe drops the env var; the verb needs the seat spelled out
    if dry_run:
        return {"cmd": cmd, "n_pass": n_pass, "n_total": n_total, "seat": who}
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("rimflow verify FAILED: %s" % (r.stdout + r.stderr).strip())
    return {"n_pass": n_pass, "n_total": n_total, "seat": who}


def file_findings(item_id, mod, findings, dry_run=False, seat=None):
    """One `rimflow finding` per failed component, per spec §1's "auto-file
    a rimflow finding (screenshot attached) and CONTINUE the run". Same seat rule as emit_verify: none -> not
    attempted, [] (the sheet and JSON name every failed component)."""
    filed = []
    who = verify_seat(seat)
    if not who:
        return filed
    for c in findings:
        name = ("MODCHECK_%s_%s" % (mod.upper(), c.name.upper()))[:60]
        cmd = py_cmd(RIMFLOW_CLI, "finding", "--from", item_id,
                     "--name", name, "--type", "modcheck-failure",
                     "--severity", "major", "--seat", who)
        if dry_run:
            filed.append({"cmd": cmd})
            continue
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError("rimflow finding FAILED: %s"
                               % (r.stdout + r.stderr).strip())
        filed.append({"component": c.name})
    return filed


def deploy_mods(mods):
    """Deploy each mod of MODS ((mod_folder, item) pairs) AND every mod of ours its composed list names
    (deploy_closure; RimWorld drops the rest), unless MODCHECK_SKIP_DEPLOY is set. Raises RuntimeError naming the mod."""
    for mod_folder, _item in mods:
        deploy_args = tuple(deploy_args_for(mod_folder))
        if os.environ.get("MODCHECK_SKIP_DEPLOY"):
            # The caller already deployed with the game DOWN and launched on that list; a re-deploy now
            # fails on any DLL the running game holds (LIVE 2026-10-07: a peer rebuilt Hum.dll mid-run).
            continue
        import time_budget  # noqa: E402 - a hung deploy holds the run and the game copy with no end
        r = subprocess.run(
            py_cmd(os.path.join(_UTILS, "deploy_custom_mods.py"),
                   *deploy_args, "--apply"),
            cwd=ROOT, capture_output=True, text=True, timeout=time_budget.DEPLOY_S)
        if r.returncode != 0:
            raise RuntimeError(
                "deploy of %s FAILED: %s"
                % (mod_folder, (r.stdout + r.stderr).strip()[-500:]))  # cut-ok: the tail of a deploy log, in an error


def test_list_ids(mods, deploy=True):
    """The packageIds of the list a run composes for MODS ((mod_folder, item) pairs): each mod's dependencies, the mod
    (a composed folder as its composed mod), its tier closure, then their own dependencies. With deploy, the mods are
    deployed first (deploy_mods). The one composition: run() and compose_only() both read it."""
    if deploy:
        deploy_mods(mods)
    package_ids = []
    for mod_folder, _item in mods:
        mod_dir = find_mod_dir(mod_folder)
        folded = composed_into(mod_folder)
        # dependencies first, then the mod: a composed folder loads as its composed mod
        package_ids.extend(d for d in mod_dependency_ids(mod_dir) if d not in package_ids)
        own = folded[1] if folded else mod_package_id(mod_dir)
        if own not in package_ids:
            package_ids.append(own)
        # the composed mod's tier closure (patches, bestiary ...), or an ordinary mod's opted-in tier
        package_ids.extend(t for t in closure_ids(mod_folder, folded) if t not in package_ids)
    return with_own_dependencies(package_ids)


def compose_only(mods):
    """`modcheck compose MOD...` (RIMMANDRAKE_FIX_STEVEDESKTOP_TOP_WASTE_HE_SAID_END_THIS): write the list that `run` would
    compose into ModsConfig and leave it there, so the caller can start its game on it. The SteveDesktop worker started
    the game on the list ModsConfig held, then `run` composed its own, found the game on the wrong list (stale_load)
    and the worker restarted it: 226 attempts in 7 days, 12.6 game-hours of cold starts on the wrong list. Only for a
    caller that owns its game (MODCHECK_STALE_KEEP_COMPOSED=1): it writes a game's list with no run. -> the packageIds."""
    if not stale_keep_composed():
        raise RuntimeError("compose leaves ModsConfig on the composed list; only a caller that owns its game may ask "
                           "(set MODCHECK_STALE_KEEP_COMPOSED=1)")
    swap_to_test_list()
    ids = test_list_ids([(m, None) for m in mods])
    compose_test_list(ids)
    prune_uninstalled(ids)
    print("COMPOSED: %d mods: %s" % (len(ids), ",".join(ids)), flush=True)
    return ids


# Danger: a game that ignores the soft stop (seen once, 2026-11-25, lesson 20261125T121710Z-BENCH-restart-driven-from-
# inside-game-lock) would hold the restart with no end. Measured need: the game exits in a few seconds after taskkill.
STOP_PATIENCE_S = 120
# Danger: the exiting game holds its BridgeTools DLLs for a few seconds, so the first copy fails (cp: Invalid argument,
# lesson 20261125T062158Z-BENCH-game-lock-py-claim-made-one). 4 tries 10 s apart outlast that many times over.
DEPLOY_TRIES = 4
DEPLOY_RETRY_S = 10
# Hang guards of one call each (time_budget classes): a lock read or pid read is a small local call; a stop is one
# taskkill behind a bridge gate (`rimflow bridge idle`, a ledger read); launch --wait bounds itself (WAIT_S 3600 s).
_CALL_S = {"mine": 1800, "pid": 1800, "stop": 1800, "launch": 3600 + 1800}


def this_game(environ=None):
    """The game this process drives: RM_GAME_INSTANCE (game_instance.env, or game_lock.py run's aim), else ArchBig."""
    return ((os.environ if environ is None else environ).get("RM_GAME_INSTANCE") or "a").strip().lower() or "a"


def _call(argv, timeout=None, env=None):
    return subprocess.run(argv, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout or 1800, env=env)


def seat_env(environ=None):
    """-> a copy of the environment whose wsl.exe children get a seat: RIMFLOW_SEAT (else AGENT_SEAT, else BENCH, the
    seat of every detached run) named in WSLENV. Under python.exe a seat set in WSL does not arrive unless WSLENV names
    it, and game_instance.stop's gate (`rimflow bridge idle`) refuses a seatless call."""
    env = dict(os.environ if environ is None else environ)
    env["RIMFLOW_SEAT"] = env.get("RIMFLOW_SEAT") or env.get("AGENT_SEAT") or "BENCH"
    names = [n for n in (env.get("WSLENV") or "").split(":") if n]
    if "RIMFLOW_SEAT" not in [n.split("/", 1)[0] for n in names]:
        names.append("RIMFLOW_SEAT")
    env["WSLENV"] = ":".join(names)
    return env


def _said(r):
    return ((r.stdout or "") + (r.stderr or "")).strip()


def owns_game(game=None, _call=None):
    """True when THIS process holds the game's driver lock (`game_lock.py mine`: its tree, or a take inherited through
    RM_HOST_GUARD_GEN across the python.exe -> wsl.exe hop). Could not look, free, or another driver's: False."""
    call = _call or globals()["_call"]
    try:
        return call(py_cmd(GAME_LOCK, "mine", game or this_game()), timeout=_CALL_S["mine"]).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def restart_onto_list(mods, why, game=None, _call=None, _deploy=None, _sleep=time.sleep, _clock=time.time):
    """Put the game this process holds onto the list run() just wrote to ModsConfig: stop it, deploy MODS with it down
    (a running game holds its DLLs), start it, wait for its bridge port. What three runs did by hand on 2026-11-25
    (design/specs/2026-11-25-bottle-loop-map-wide/live_sitting.sh). Only on a game `game_lock.py mine` calls this
    process's. `why`: the reasons the running load is not the list. -> the record {game, why, steps, restarted,
    refused}: refused names the step and its words when the restart did not happen; nothing raises."""
    call = _call or globals()["_call"]
    deploy = _deploy or deploy_mods
    game = (game or this_game()).strip().lower()
    try:
        rf = os.path.join(ROOT, "src", "RimMandrake", "rimflow")
        if rf not in sys.path:
            sys.path.append(rf)
        import game_names
        show = game_names.show(game)
    except Exception:  # noqa: BLE001 - the name is for the reader; the letter still drives
        show = game
    rec = {"game": show, "why": list(why), "steps": [], "restarted": False, "refused": None}

    env = seat_env()

    def step(name, argv, timeout):
        try:
            r = call(argv, timeout=timeout, env=env)
        except (OSError, subprocess.SubprocessError) as e:
            r = subprocess.CompletedProcess(argv, None, "", "%s: %s" % (type(e).__name__, e))
        rec["steps"].append({"step": name, "rc": r.returncode, "said": _said(r)[-400:]})  # cut-ok: a step's tail
        return r

    def refuse(text, stopped=True):
        if stopped:
            text += "; the game is left stopped"
        rec["refused"] = text
        print("RESTART REFUSED: %s: %s" % (show, text), file=sys.stderr, flush=True)
        return rec

    r = step("mine", py_cmd(GAME_LOCK, "mine", game), _CALL_S["mine"])
    if r.returncode != 0:
        return refuse("this process does not hold the game's lock, so it is never stopped: %s" % _said(r), False)
    print("RESTART: %s is not on the composed list (%s); stopping it, deploying, starting it on the list"
          % (show, "; ".join(why)[:300]), file=sys.stderr, flush=True)
    purpose = "modcheck: restart %s onto its composed list" % show
    r = step("stop", py_cmd(GAME_INSTANCE, "stop", "--instance", game, "--for", purpose), _CALL_S["stop"])
    if r.returncode != 0:
        return refuse("stop: %s" % _said(r), False)

    def gone(patience):
        t0 = _clock()
        while True:
            p = step("pid", py_cmd(GAME_INSTANCE, "pid", game), _CALL_S["pid"])
            if p.returncode == 0 and not (p.stdout or "").strip():
                return True
            if _clock() - t0 >= patience:
                return False
            _sleep(5)
    if not gone(STOP_PATIENCE_S):
        step("stop --force", py_cmd(GAME_INSTANCE, "stop", "--instance", game, "--force", "--for", purpose),
             _CALL_S["stop"])
        if not gone(STOP_PATIENCE_S):
            return refuse("the game is still running %d s after a forced stop" % (2 * STOP_PATIENCE_S), False)
    err = None
    for i in range(DEPLOY_TRIES):
        try:
            deploy(mods)
            err = None
            rec["steps"].append({"step": "deploy", "rc": 0, "said": "try %d" % (i + 1)})
            break
        except (RuntimeError, OSError, subprocess.SubprocessError) as e:     # a hung deploy too: never an escape
            err = "%s: %s" % (type(e).__name__, e)
            rec["steps"].append({"step": "deploy", "rc": 1, "said": err[-400:]})  # cut-ok: a deploy error's tail
            if i + 1 < DEPLOY_TRIES:
                _sleep(DEPLOY_RETRY_S)
    if err is not None:
        return refuse("deploy with the game down failed %d times: %s" % (DEPLOY_TRIES, err))
    r = step("launch", py_cmd(GAME_INSTANCE, "launch", game, "--wait"), _CALL_S["launch"])
    if r.returncode != 0:
        return refuse("launch: %s" % _said(r))
    rec["restarted"] = True
    print("RESTARTED_ONTO_LIST: %s: %s" % (show, _said(r)[-200:]), file=sys.stderr, flush=True)  # cut-ok: a line
    return rec


def prepare_live_list(mods, keep, _hooks=None):
    """The list run() tests on, made live: swap to MINIMAL, compose MODS, drop what this host cannot load, deploy. When
    this process holds the game (owns_game) and the running load is not the list (verify_loaded_list), the game is
    restarted onto it (restart_onto_list, which deploys with the game down), and so is a held game whose running load
    refused the deploy (a DLL in use). keep (MODCHECK_KEEP_MODLIST): the caller's list, never swapped or restarted;
    MODCHECK_STALE_KEEP_COMPOSED: the caller restarts its own game (the SteveDesktop worker), so nothing restarts here.
    -> (package_ids, the restart record or None)."""
    h = {"swap": swap_to_test_list, "ids": lambda m: test_list_ids(m, deploy=False), "compose": compose_test_list,
         "prune": prune_uninstalled, "owns": owns_game, "gap": lambda ids: verify_loaded_list(ids, False),
         "restart": restart_onto_list, "deploy": deploy_mods}
    h.update(_hooks or {})
    if not keep:
        h["swap"]()
    package_ids = h["ids"](mods)
    if keep:
        h["deploy"](mods)
        return package_ids, None
    h["compose"](package_ids)
    h["prune"](package_ids)
    owns = not stale_keep_composed() and h["owns"]()     # the SteveDesktop worker restarts its own game
    restart = None
    if owns:
        gap = h["gap"](package_ids)
        blind = [g for g in gap if WSL_NO_ROUTE in g]
        if blind:   # this process cannot reach any game: a restart and a deploy change nothing it could then read
            raise RuntimeError("modcheck could not look at the running load, so the held game is not restarted: %s"
                               % blind[0])
        if gap:
            restart = h["restart"](mods, gap)
            if restart.get("restarted"):
                return package_ids, restart
    try:
        h["deploy"](mods)
    except RuntimeError as e:
        if not owns or restart is not None:
            raise
        restart = h["restart"](mods, ["the deploy was refused while the game ran: %s" % e])
        if not restart.get("restarted"):
            raise
    return package_ids, restart


def run(mods, debug=False, dry_run=False, situational=False, policy="abort", targets=None, seat=None,
        canary=False, validity=False):
    """`mods`: list of (mod_folder_name, item_id) pairs. Full orchestration
    per spec §2. `dry_run=True` skips every live/subprocess side effect and
    is how `selftest.py` exercises the sequencing without a game or a
    filesystem write outside `Transient/`.

    `targets`: {mod: targeting.resolve() selection} -- run only those chains (owner 2026-10-25, targeted runs). The
    site hold still runs before every selected chain; the summary, sheet JSON and verify config carry the selection;
    and a targeted run never overwrites the mod's full-suite status entry (it is not a full-suite verdict).
    `seat`: the ledger seat for verify/findings when the environment does not carry one (see verify_seat).
    `canary` / `validity`: option B guards passed to run_suite (modcheck/validity.py); both off by default."""
    targets = targets or {}
    from status import record_run  # noqa: E402

    results = {}
    keep = keep_modlist()
    stale_load = []             # mods refused because the running load is not the composed list
    try:
        restart = None
        if not dry_run:
            # Swap, compose, prune and deploy (prepare_live_list). ModsConfig names the next load only, and RimWorld
            # silently drops an activeMods id whose folder is absent from the game's Mods directory (the repo is never
            # what the game loads). A caller that holds the game's
            # lock gets the game restarted onto the list here; any other caller owns the restart, and a running load
            # that is not the list reads UNMEASURED stale_load below.
            package_ids, restart = prepare_live_list(mods, keep)
        for mod_folder, item_id in mods:
            if dry_run:
                # Deliberately does not resolve the mod folder or import its
                # validation.py -- dry_run proves the ORCHESTRATION sequence
                # (swap/restore/status calls) without needing a real mod on
                # disk, which is what lets a mod-agnostic selftest exercise it.
                results[mod_folder] = {"chains": [], "all_green": True,
                                       "findings": [], "dry_run": True}
                if targets.get(mod_folder):
                    results[mod_folder]["targeted"] = targets[mod_folder]
                continue
            mod_dir = find_mod_dir(mod_folder)
            suite = load_validation(mod_dir)
            walk, ns = northstar_for(mod_folder)
            fl = visual_floor(suite, ns)
            why = refusal(fl, targeted=bool(targets.get(mod_folder)))
            if why:
                # Refused BEFORE the game is touched: a mod whose stated
                # experience has no test cannot be validated by running it.
                summary = {"chains": [], "all_green": False, "findings": [],
                           "refused": why, "visual": [],
                           "visual_all_green": False, "state_all_green": False,
                           "walk": walk, "bar": fl["bar"]}
                results[mod_folder] = summary
                if not targets.get(mod_folder):     # a targeted run never writes the full-suite status entry
                    record_run(mod_folder, mod_dir,
                              "%s@%d" % (mod_folder, int(time.time())),
                              False, walk=walk, refused=why)
                continue
            sel = targets.get(mod_folder)
            run_this = suite
            if sel:
                import targeting  # noqa: E402
                run_this = targeting.filtered(suite, sel["chains"])
                print("[modcheck] %s TARGETED: %d of %d chains: %s" % (mod_folder, len(run_this.chains),
                      len(suite.chains), ", ".join(sel["chains"])), file=sys.stderr)
            # MODCHECK_GATE_FIX_KEPT_GAMES_OLD_LOG: the gate reads the kept game's log, so its refusal is this job's only
            # when that game runs this job's list. J20261106T093115Z-46384f, -97f464 and -be8939 died in 2 s on Pyrelands'
            # bad load, the filler braked; a different list goes stale_load below and the worker restarts onto its own.
            gate_refused = None
            try:
                ensure_playing_map()
            except LaunchGateRefused as e:
                gate_refused = e
            # a session already Playing may be on the PREVIOUS list (ModsConfig names the next load): never certify it
            stale = verify_loaded_list(keep_want(package_ids, mod_package_id(mod_dir), [n for n, _ in run_this.chains],
                                                 getattr(run_this, "without_mod_chains", ()), keep), keep)
            if gate_refused is not None:
                if not stale:
                    raise gate_refused
                print("[modcheck] %s: no map started; the kept game's log is not this job's list: %s"
                      % (mod_folder, gate_refused), file=sys.stderr, flush=True)
            if stale:
                if stale[0].startswith(NOT_INSTALLED):
                    # not stale_load: no restart loads a mod this host lacks
                    why = "UNMEASURED: %s (install it; a restart cannot load it): %s" % (stale[0], "; ".join(stale[1:]))
                    cause = "mod_not_installed"
                else:
                    why = "UNMEASURED: the running load is not the composed list (restart the game on it): %s" % (
                        "; ".join(stale))
                    cause = "stale_load"
                    stale_load.append(mod_folder)
                print("[modcheck] %s HARNESS %s" % (mod_folder, why), file=sys.stderr, flush=True)
                results[mod_folder] = {"chains": [], "all_green": False, "findings": [], "refused": why,
                                       "unmeasured": cause, "walk": walk}
                if restart:
                    results[mod_folder]["restarted_onto_list"] = restart
                if sel:
                    results[mod_folder]["targeted"] = dict(sel, of_chains=len(suite.chains))
                try:
                    write_sheet(mod_folder, results[mod_folder])
                except Exception as ex:  # noqa: BLE001 - the log line above stands
                    print("[modcheck] stale-load sheet not written: %s: %s" % (type(ex).__name__, ex), file=sys.stderr)
                continue                # no status entry: not a verdict on the mod
            ensure_test_profile()
            # TESTQ_SWEEP_WIRE_FLOWWORKS_DRIVERS: with --drivers on (the SteveDesktop worker), the external live drivers
            # whose result files the selected chains read run now, so those rows are measured at this mod hash instead
            # of reading UNMEASURED. A driver may leave the menu or a fresh map: the map and profile are re-established.
            import drivers as _DRV  # noqa: E402
            drv = _DRV.run(run_this, mod_dir, [n for n, _ in run_this.chains], cwd=ROOT,
                           after=lambda _rec: (ensure_playing_map(), ensure_live_colony(_rec)))
            if drv:
                try:
                    ensure_test_profile()
                except RuntimeError as e:
                    # a driver that died mid bridge call leaves an UNKNOWN outcome and every later mutating call is
                    # refused (testq J20261026T182927Z-c2508c): write the sheet with the drivers' receipts, never crash
                    why = "after the live drivers: %s" % e
                    print("[modcheck] %s HARNESS %s" % (mod_folder, why), file=sys.stderr, flush=True)
                    results[mod_folder] = {"chains": [], "all_green": False, "findings": [], "refused": why,
                                           "walk": walk, "drivers": drv}
                    if sel:
                        results[mod_folder]["targeted"] = dict(sel, of_chains=len(suite.chains))
                    try:
                        write_sheet(mod_folder, results[mod_folder])
                    except Exception as ex:  # noqa: BLE001 - the log line above and the drivers' tails still stand
                        print("[modcheck] refused sheet not written: %s: %s" % (type(ex).__name__, ex), file=sys.stderr)
                    continue
            gate = None
            import gate as _G  # noqa: E402
            if _G.mode() != _G.OFF:
                import reuse as _RU  # noqa: E402
                gate = _G.Gate(run_this, mod_folder, mod_dir, package_ids,
                               {"situational": situational, "policy": policy, "hold": True, "canary": bool(canary),
                                "validity": bool(validity), "reuse": _RU.mode()},
                               full_suite=suite)
            from rimdrive import Session  # noqa: E402
            with Session(lock=None) as s:
                summary = run_suite(run_this, s, debug=debug, mod=mod_folder, floor_suite=suite,
                                    situational=situational, policy=policy, hold_site=True,
                                    canary=canary, validity=validity,
                                    scope=(sel or {}).get("scope"), gate=gate, targeted=bool(sel))
            if drv:
                summary["drivers"] = drv
            if sel:
                summary["targeted"] = dict(sel, of_chains=len(suite.chains))
            if situational:
                try:           # SHADOW-mode Jev routing of FAIL components; absent key => one UNAVAILABLE row
                    import jev_triage  # noqa: E402
                    summary["jev_shadow"] = jev_triage.triage_summary(summary)
                except Exception:   # noqa: BLE001 - Jev must never be able to break a run
                    summary["jev_shadow"] = []
            if restart:
                summary["restarted_onto_list"] = restart
            results[mod_folder] = summary
            sheet_path = write_sheet(mod_folder, summary)
            verify_err = None
            try:
                import targeting  # noqa: E402
                v = emit_verify(item_id, mod_folder, "min+%s %s" % (mod_folder, targeting.config_tag(sel)), summary,
                                sheet_path, seat=seat)
                if v.get("seat") == "UNKNOWN":
                    print("[modcheck] %s: seat UNKNOWN (no --seat, RIMFLOW_SEAT or AGENT_SEAT here): ledger verify "
                          "and findings NOT written; record it by hand: %s" % (mod_folder, v["skipped"]), file=sys.stderr)
                if summary["findings"]:
                    file_findings(item_id, mod_folder, summary["findings"], seat=seat)
            except RuntimeError as ex:
                if "never been filed" in str(ex):
                    # No ledger item for this mod's run (the default MODCHECK_<MOD>_RUN_1 is never filed): the sheet and
                    # JSON are the evidence; a missing item must not abort the rest of a batch (LIVE 2026-10-07).
                    print("[modcheck] %s: no ledger item %s; sheet %s only" % (mod_folder, item_id, sheet_path),
                          file=sys.stderr)
                else:
                    verify_err = ex      # raised AFTER the status record below: a ledger refusal never loses the run
            if sel:
                # A targeted run is not a full-suite verdict: the mod's status entry (its GREEN/RED) is left alone.
                print("[modcheck] %s: targeted run, status entry untouched; sheet %s" % (mod_folder, sheet_path),
                      file=sys.stderr)
            else:
                # a chain the known-good gate skipped was not measured: such a run never writes a GREEN entry; with
                # no measured failure it reads UNMEASURED naming the chains, as a suite that measured nothing does
                # (status.unmeasured_cause; RIMMANDRAKE_SPLIT_RED_FROM_UNMEASURED_STATUS_ENTRY_LIES)
                import status as _ST  # noqa: E402
                record_run(mod_folder, mod_dir,
                          "%s@%d" % (mod_folder, int(time.time())),
                          summary["all_green"] and not (summary.get("gate") or {}).get("skipped"), walk=walk,
                          unmeasured=_ST.unmeasured_cause(summary))
            if verify_err is not None:
                raise verify_err
    finally:
        # No restore step (the owner, 2026-10-24): ModsConfig keeps the composed list. FULL.LATEST is the old 1.6
        # wide list, whose Workshop mods with no 1.7 rang disk.rimworld_version_off wherever a run wrote it back.
        if not dry_run and not keep and stale_load:
            print("STALE_LOAD: %s: ModsConfig left on the composed list; restart the game on it and run again"
                  % ",".join(stale_load), flush=True)
    return results


def stale_keep_composed():
    """MODCHECK_STALE_KEEP_COMPOSED=1 (set by the SteveDesktop testq worker, which owns its game and restarts it
    itself): run() does not restart the game onto its list, and `compose` is allowed."""
    return os.environ.get("MODCHECK_STALE_KEEP_COMPOSED") == "1"


def finding_for_json(c):
    """One summary.findings entry as data. The list holds suite.Component objects (file_findings reads c.name);
    json.dumps(default=str) wrote them as '<suite.Component object at 0x...>' (MODCHECK_FINDINGS_FIX_WRITTEN_AS_REPR)."""
    if isinstance(c, dict):
        return {"name": c.get("name"), "verdict": c.get("verdict"), "detail": c.get("detail", "")}
    return {"name": getattr(c, "name", str(c)), "verdict": getattr(c, "verdict", None),
            "detail": getattr(c, "detail", "")}


def summary_for_json(summary):
    """`summary` with findings serialised as {name, verdict, detail}; the in-memory summary is left untouched."""
    if not isinstance(summary, dict) or not summary.get("findings"):
        return summary
    out = dict(summary)
    out["findings"] = [finding_for_json(c) for c in summary["findings"]]
    return out


def write_sheet(mod, summary):
    from report import render  # noqa: E402
    os.makedirs(SHEET_DIR, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    path = os.path.join(SHEET_DIR, "%s_%s.html" % (mod, stamp))
    with open(path, "w", encoding="utf-8") as f:
        f.write(render(mod, summary))
    # The same run as machine-readable data (acceptance items say "results JSON"; the HTML sheet alone is not that).
    with open(path[:-5] + ".json", "wb") as f:
        import clockgate as _CG  # noqa: E402
        # every benign/resumed stop clockgate passed over (time + cause), so the run's BENIGN calls can be audited later
        f.write(json.dumps({"mod": mod, "stamp": stamp, "summary": summary_for_json(summary),
                            "benign_stops": [dict(b) for b in _CG.BENIGN_STOPS]},
                           indent=1, default=str).encode("utf-8"))
    try:        # the known-good gate's history: one line per freshly run chain with a manifest (modcheck/gate.py)
        import gate as _G  # noqa: E402
        _G.index_run(mod, summary, path[:-5] + ".json")
        for m in _G.record_misses(mod, summary, path[:-5] + ".json"):
            print("[modcheck] GATE MISS %s: the chain was known good and is not now" % m["detail"], file=sys.stderr)
    except Exception as ex:  # noqa: BLE001 - the sheet is the evidence; a lost index line only costs a future skip
        print("[modcheck] gate index not written: %s: %s" % (type(ex).__name__, ex), file=sys.stderr)
    return path
