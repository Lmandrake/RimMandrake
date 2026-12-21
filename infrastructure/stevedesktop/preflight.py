#!/usr/bin/env python3
"""preflight.py - refuse (or fix) what would make a testq job INVALID, before it takes the game.

RIMMANDRAKE_TESTQ_PREFLIGHT_REFUSE_BEFORE_THE_GAME. Of 86 jobs since 2026-11-06, 26 ended INVALID and made no rows. The worker's
cmd_start runs `check(job, ...)` after the source_sha test and before it spawns an attempt: a refusal is a finished
attempt, outcome REFUSED / cause PREFLIGHT, whose note names the check and the reason; no deploy, no load, no guard.

Only causes that HAPPENED have a check (the census is in design/RimMandrake/testq_preflight_2026-11-12.md):

  swap_marker   10 of 26: a stale ModsConfig.swap-active.json made `modset_builder --tier T --apply` refuse
                (marker's before-copy gone, or the live list neither its tier list nor its before-copy). The check runs
                modset_builder's own repair_game_reset + take_before_copy on a COPY of the marker, before-copy and live
                list, so it can never disagree with the real swap. The builder itself sets aside a marker whose holder
                is dead (RIMMANDRAKE_CLEAR_STALE_SWAP_MARKER_NOBODY_OWNS_ARCHSMALL_LIST); one whose holder lives, or
                that it cannot see, is SwapHeld and is never moved here. On any other refusal the marker is moved aside to
                `<marker>.stale-<UTC>` (the hand fix of 2026-11-12) and the move is logged in the result note; a fix
                that does not clear the refusal is a PREFLIGHT refusal. TESTQ_PREFLIGHT_MARKER_FIX=0 only reports.
  dll_current   a job whose mod's committed DLL no longer matches its committed C# (dll_source_stamp.py MISMATCH) runs
                the old code and reads as the mod's fault. Read from git blobs at the job's source_sha.
  proof_lines   a proofs job whose clause has no `live-proof X:` line at source_sha could only read UNMEASURED after a
                whole load (run_proofs). None happened as INVALID yet; the check is one blob read.

  audio_driver  (RIMMANDRAKE_DISABLE_STEVE_SONIC_STUDIO_DRIVER_SOUND_IS_UNUSED) SteveDesktop's register fault needs the ASUS
                Sonic Studio kernel audio driver AVoluteSS3Vad (steve_fault_diagnosis.md); it was turned off for good on
                2026-11-21 (Start=4). Windows Update or ASUS Armoury Crate may put it back silently. A job is refused while
                the driver is loaded (SCM RUNNING) or re-enabled (registry Start other than 4: it loads at the next boot).
                No such service (Archmagi, any machine without it) passes; an unreadable state is skipped, never refused.
                TESTQ_PREFLIGHT_AUDIO_DRIVER=0 turns it off (set it if the driver is turned back on on purpose).
  rimbridge_version  (HARNESS_REPAIR_CAUSE_4C678AD7, 2026-12-07) Steve1 and Steve2 cut over to RimWorld 1.7 while their
                local `Mods/3727949765` (`brrainz.rimbridgeserver`, synced by `sync_test_mods.py`) stayed on 2.3.0 (1.6
                only, no `1.7/` folder); `rimworld/get_ui_layout` timed out after 2000 ms on every VEF faction dialog and
                stopped 10 Pyrelands jobs with `modal_stuck`. A local `brrainz.rimbridgeserver` that lacks the game's
                major.minor version in `<supportedVersions>` (or lacks `<major.minor>/` when versioned folders exist) is
                refused before the job runs; Workshop games without a local copy or unreadable `Version.txt` are skipped.
                TESTQ_PREFLIGHT_RIMBRIDGE_VERSION=0 turns it off.
  display_sleep (HARNESS_REPAIR_CAUSE_4C678AD7_2, 2026-12-07) On RimWorld 1.7 (Waylith), Windows display sleep
                (GUID_CONSOLE_DISPLAY_STATE=0) sets Win32Platform.DisplayOff=true -> _occluded=true -> ShouldPresent=false,
                so EngineApplication.RunFrame runs OnUpdate (the bridge still answers) and returns before
                FrameRenderer.CaptureFrame (stopping both OnGUI and screenshots); rimworld/get_ui_layout then times out
                after 2000 ms on Dialog_NewFactionSpawning even with RimBridgeServer 2.8.0. On SteveDesktop (or with
                TESTQ_PREFLIGHT_DISPLAY_SLEEP=1), a non-zero AC VIDEOIDLE timeout is refused before the job runs; other
                hosts (Archmagi) and unreadable powercfg states are skipped, never refused.
                TESTQ_PREFLIGHT_DISPLAY_SLEEP=0 turns it off.

Opt-in (never the cause of an INVALID, and 10 s each): TESTQ_PREFLIGHT_TIER_BUILD=1 runs `modset_builder --tier T`
(its plan, no --apply) and refuses on an unknown tier or a REFUSING line - not on NOT INSTALLED, which the deploy that
follows may cure.

TESTQ_PREFLIGHT=0 turns the whole thing off. Every check that cannot read what it needs says so in `skipped` and lets the
job through: a preflight must never refuse on its own blindness.
"""
import datetime
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
_UTILS = os.path.abspath(os.path.join(HERE, "..", "..", "src", "RimMandrake", "Utils"))
if _UTILS not in sys.path:
    sys.path.append(_UTILS)
import time_budget  # noqa: E402


def load_modset_builder(runner):
    """-> the runner's modset_builder module, or None. Importing runs no scan (main() does)."""
    utils = os.path.join(runner, "src", "RimMandrake", "Utils")
    if not os.path.isfile(os.path.join(utils, "modset_builder.py")):
        return None
    if utils not in sys.path:
        sys.path.insert(0, utils)
    try:
        import modset_builder as MB
        return MB
    except Exception:       # noqa: BLE001 - an unimportable builder is a skipped check, not a refusal
        return None


def swap_refusal(MB, config, backups, tier, notes=None):
    """-> the RestoreRefused text modset_builder.take_before_copy WOULD raise for this tier, else None.
    Runs the real functions on a temp copy of the marker, the before-copy it names and the live list. `notes` (a list)
    gets what the builder printed (its SET ASIDE line, when it set a dead holder's marker aside on the copy)."""
    marker = os.path.join(backups, MB.SWAP_MARKER)
    if not os.path.exists(marker) or not os.path.exists(config):
        return None
    tmp = tempfile.mkdtemp(prefix="preflight_swap_")
    try:
        tb = os.path.join(tmp, "backups")
        os.makedirs(tb)
        shutil.copy2(marker, os.path.join(tb, MB.SWAP_MARKER))
        try:
            with open(marker) as fh:
                before = json.load(fh).get("before")
        except (ValueError, OSError, AttributeError):
            before = None
        if isinstance(before, str) and os.path.exists(os.path.join(backups, os.path.basename(before))):
            shutil.copy2(os.path.join(backups, os.path.basename(before)), os.path.join(tb, os.path.basename(before)))
        tc = os.path.join(tmp, "ModsConfig.xml")
        shutil.copy2(config, tc)
        try:
            import contextlib
            import io
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):     # its set-aside note names the temp copy: returned, not printed
                MB.take_before_copy(tc, tb, tier)
            if notes is not None:
                notes.append(buf.getvalue().replace(tb, backups))
            return None
        except getattr(MB, "SwapHeld", ()) as e:
            # its holder lives, or the builder could not see it: never moved aside (it would cut a live swap)
            return "HELD: " + str(e).replace(tb, backups)
        except MB.RestoreRefused as e:
            return str(e).replace(tb, backups)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def move_marker_aside(MB, backups, now=None):
    """-> the new path of the stale marker (kept for the record, never deleted)."""
    marker = os.path.join(backups, MB.SWAP_MARKER)
    stamp = (now or datetime.datetime.now(datetime.timezone.utc)).strftime("%Y%m%dT%H%M%SZ")
    dst = "%s.stale-%s" % (marker, stamp)
    os.replace(marker, dst)
    return dst


def check_swap_marker(job, MB, config, backups, fix=True):
    """-> (refusal or None, fix note or None). Tier jobs only: the others never swap the list."""
    import schema as S
    tier = S.tier_of(job)
    if not tier or MB is None:
        return None, None
    notes = []
    why = swap_refusal(MB, config, backups, tier, notes)
    if why is None:
        if fix and any("SET ASIDE" in n for n in notes):
            # the builder at main sets this dead holder's marker aside itself, but the swap runs at the job's source_sha,
            # whose builder may predate that and refuse it: move the real one aside now
            moved = move_marker_aside(MB, backups)
            return None, "stale swap marker moved aside to %s (%s)" % (moved, " ".join(notes).strip()[:200])
        return None, None
    if not fix or why.startswith("HELD: "):
        return "swap marker blocks the tier switch: " + why[-300:], None
    moved = move_marker_aside(MB, backups)
    note = "stale swap marker moved aside to %s (it blocked tier %s: %s)" % (moved, tier, why[:160])
    again = swap_refusal(MB, config, backups, tier)
    if again is not None:
        return "swap marker moved aside but the tier switch is still refused: " + again[-300:], note
    return None, note


def _stamp_dirs(job, src_root):
    """-> the src/<tier>/<mod> directories (repo-relative) of the mods this job deploys."""
    import schema as S
    known, folded, composed = S.deploy_catalog(src_root)
    mods = ([] if S.is_proofs(job) else [job["mod"]]) + list(job.get("deploy") or [])
    out = []
    for m in mods:
        if m in folded or m in composed:
            continue
        for t in S._SRC_TIERS:
            if os.path.isdir(os.path.join(src_root, t, m)):
                out.append("src/%s/%s" % (t, m))
                break
    return out


def check_dll_current(job, clone):
    """-> (refusal or None, skipped reason or None): every *.dll.srchash under the job's mod dirs, at source_sha."""
    sys.path.insert(0, os.path.join(clone, "src", "RimMandrake", "Utils"))
    try:
        import dll_source_stamp as D
    except Exception as e:      # noqa: BLE001
        return None, "dll_source_stamp not importable (%s)" % type(e).__name__
    finally:
        sys.path.pop(0)
    dirs = _stamp_dirs(job, os.path.join(clone, "src"))
    rev = job["source_sha"]
    cat = D.BatchCat(clone)
    bad = []
    try:
        for d in dirs:
            for stamp in D.ls_tree(rev, d, clone):
                if not stamp.endswith(".dll.srchash"):
                    continue
                r = D.recompute_stamp(cat, rev, stamp, clone)
                if r.status in ("MISMATCH", "CSPROJ_MISSING", "MALFORMED"):
                    bad.append("%s %s: %s" % (r.status, stamp[:-len(".srchash")], "; ".join(r.detail[:2])))
    finally:
        cat.close()
    if bad:
        return "DLL older than its source at %s: %s" % (rev[:10], " | ".join(bad)[:400]), None
    return None, None


def check_proof_lines(job, clone, proofs_rel="infrastructure/state/live_proofs"):
    """-> refusal or None: each proofs clause must have its `live-proof X:` line in the item's file at source_sha."""
    import schema as S
    if not S.is_proofs(job):
        return None
    rel = "%s/%s.txt" % (proofs_rel, job["item"])
    r = subprocess.run(["git", "-C", clone, "show", "%s:%s" % (job["source_sha"], rel)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return "no proofs file %s at %s" % (rel, job["source_sha"][:10])
    lines = S.proof_lines(r.stdout)
    miss = [c for c in job["selector"]["proofs"] if c not in lines]
    return ("no `live-proof %s:` line in %s at %s" % (", ".join(miss), rel, job["source_sha"][:10])) if miss else None


AUDIO_DRIVER = "AVoluteSS3Vad"
WIN32 = "/mnt/c/Windows/System32"


def read_driver(name=AUDIO_DRIVER, win32=WIN32, runner=subprocess.run):
    """-> (start, state): registry Start as an int (None: no such key) and the SCM state word (RUNNING, STOPPED, ...;
    ABSENT: no such service). Raises OSError/ValueError when it cannot read (no Windows interop, odd output)."""
    key = "HKLM\\SYSTEM\\CurrentControlSet\\Services\\" + name
    # budget: danger=a hung reg.exe or sc.exe (WSL interop) holds the SteveDesktop worker's preflight, and so the lane; never
    # budget: reached in the 14 days to 2026-11-24; no record of its run
    r = runner([os.path.join(win32, "reg.exe"), "query", key, "/v", "Start"], capture_output=True, text=True, timeout=30)
    start = None
    if r.returncode == 0:
        for line in r.stdout.splitlines():
            p = line.split()
            if len(p) == 3 and p[0] == "Start" and p[1] == "REG_DWORD":
                start = int(p[2], 16)
        if start is None:
            raise ValueError("reg.exe gave no Start value: %r" % r.stdout[-120:])
    elif "unable to find" not in (r.stdout + r.stderr):
        raise ValueError("reg.exe exit %d: %r" % (r.returncode, (r.stdout + r.stderr)[-120:]))
    # budget: danger=a hung reg.exe or sc.exe (WSL interop) holds the SteveDesktop worker's preflight, and so the lane; never
    # budget: reached in the 14 days to 2026-11-24; no record of its run
    s = runner([os.path.join(win32, "sc.exe"), "query", name], capture_output=True, text=True, timeout=30)
    if "1060" in s.stdout + s.stderr:
        return start, "ABSENT"
    for line in s.stdout.splitlines():
        p = line.split()
        if p and p[0] == "STATE" and len(p) >= 4:
            return start, p[3]
    raise ValueError("sc.exe exit %d gave no STATE: %r" % (s.returncode, (s.stdout + s.stderr)[-120:]))


def driver_verdict(start, state):
    """-> OFF | ABSENT | LOADED | ENABLED. Pure. LOADED and ENABLED are the driver's silent return."""
    if state == "RUNNING":
        return "LOADED"
    if start is None and state == "ABSENT":
        return "ABSENT"
    if start != 4:
        return "ENABLED"
    return "OFF"


def check_audio_driver(read=read_driver):
    """-> (refusal or None, skipped reason or None)."""
    try:
        start, state = read()
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        return None, "cannot read %s (%s: %s)" % (AUDIO_DRIVER, type(e).__name__, str(e)[:100])
    v = driver_verdict(start, state)
    if v in ("OFF", "ABSENT"):
        return None, None
    return ("%s (ASUS Sonic Studio audio driver) is %s (Start=%s, state %s): SteveDesktop's register fault returns with it. "
            "Turn it off: reg add HKLM\\SYSTEM\\CurrentControlSet\\Services\\%s /v Start /t REG_DWORD /d 4 /f, then reboot"
            % (AUDIO_DRIVER, "LOADED" if v == "LOADED" else "re-enabled", start, state, AUDIO_DRIVER)), None


def read_display_timeout(win32=WIN32, runner=subprocess.run):
    """-> AC display sleep timeout (VIDEOIDLE) in seconds (0 = Never). Raises OSError/ValueError when unreadable."""
    argv = [os.path.join(win32, "powercfg.exe"), "/query", "SCHEME_CURRENT", "SUB_VIDEO", "VIDEOIDLE"]
    r = runner(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=time_budget.CALL_S)
    if r.returncode != 0:
        raise ValueError("powercfg.exe exit %d: %r" % (r.returncode, (r.stdout + r.stderr)[-120:]))
    m = re.search(r"Current AC Power Setting Index:\s*0x([0-9a-fA-F]+)", r.stdout)
    if not m:
        raise ValueError("powercfg.exe gave no AC VIDEOIDLE index: %r" % r.stdout[-120:])
    return int(m.group(1), 16)


def check_display_sleep(read=read_display_timeout):
    """-> (refusal or None, skipped reason or None): SteveDesktop AC display sleep must be 0 (Never) so RimWorld 1.7
    Waylith does not receive DisplayOff and stop FrameRenderer.CaptureFrame (OnGUI + screenshots)."""
    try:
        timeout_s = read()
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        return None, "cannot read VIDEOIDLE (%s: %s)" % (type(e).__name__, str(e)[:100])
    if timeout_s == 0:
        return None, None
    return ("AC display sleep timeout (VIDEOIDLE) is %d s (want 0): RimWorld 1.7 (Waylith) stops OnGUI and screenshots "
            "when Windows turns off the display (DisplayOff -> _occluded), causing get_ui_layout timeouts and modal_stuck. "
            "Turn it off: powercfg /change monitor-timeout-ac 0" % timeout_s), None


def _resolve_game_dir(runner, game_dir=None, env=None):
    """-> the game install directory holding Version.txt and Mods/, or None if unresolvable."""
    if game_dir:
        return game_dir
    if env and env.get("TESTQ_MODS_DIR"):
        return os.path.dirname(os.path.abspath(env["TESTQ_MODS_DIR"]))
    utils = os.path.join(runner, "src", "RimMandrake", "Utils")
    if not os.path.isfile(os.path.join(utils, "game_paths.py")):
        return None
    if utils not in sys.path:
        sys.path.insert(0, utils)
    try:
        import game_paths as gp
        return gp.GAME_DIR
    except Exception:       # noqa: BLE001 - unimportable game_paths skips, never refuses
        return None


def check_rimbridge_version(runner, game_dir=None, env=None):
    """-> (refusal or None, skipped reason or None): a local brrainz.rimbridgeserver must support the game's RimWorld
    major.minor version (HARNESS_REPAIR_CAUSE_4C678AD7, 2026-12-07). Workshop installs (no local copy) and unreadable
    Version.txt skip, never refuse."""
    gdir = _resolve_game_dir(runner, game_dir=game_dir, env=env)
    if not gdir or not os.path.isdir(gdir):
        return None, "game dir unreadable (%s)" % (gdir or "none")
    ver_path = os.path.join(gdir, "Version.txt")
    try:
        with open(ver_path, encoding="utf-8", errors="replace") as fh:
            raw_ver = fh.read().strip().splitlines()[0].strip()
    except (OSError, IndexError) as e:
        return None, "cannot read game version from %s (%s)" % (ver_path, type(e).__name__)
    m = re.match(r"(\d+\.\d+)", raw_ver)
    if not m:
        return None, "cannot parse game version from %s: %r" % (ver_path, raw_ver[:60])
    mm = m.group(1)
    mods_dir = os.path.join(gdir, "Mods")
    if not os.path.isdir(mods_dir):
        return None, "no Mods dir at %s" % mods_dir
    try:
        entries = sorted(os.listdir(mods_dir))
    except OSError as e:
        return None, "cannot list %s (%s)" % (mods_dir, type(e).__name__)
    for name in entries:
        mod_dir = os.path.join(mods_dir, name)
        about = os.path.join(mod_dir, "About", "About.xml")
        if not os.path.isfile(about):
            continue
        try:
            root = ET.parse(about).getroot()
        except (OSError, ET.ParseError):
            continue
        pid = None
        for child in root:
            if child.tag.lower() == "packageid":
                pid = (child.text or "").strip().lower()
                break
        if pid != "brrainz.rimbridgeserver":
            continue
        mod_ver = "unknown"
        sv = None
        for child in root:
            tag = child.tag.lower()
            if tag == "modversion" and (child.text or "").strip():
                mod_ver = child.text.strip()
            elif tag == "supportedversions":
                sv = [(li.text or "").strip() for li in child if (li.text or "").strip()]
        try:
            vdirs = sorted(e for e in os.listdir(mod_dir)
                           if re.fullmatch(r"\d+\.\d+", e) and os.path.isdir(os.path.join(mod_dir, e)))
        except OSError:
            vdirs = []
        if sv is None and not vdirs:
            return None, "cannot read supportedVersions from %s" % about
        if (sv is not None and mm not in sv) or (vdirs and mm not in vdirs):
            return ("local brrainz.rimbridgeserver (%s, v%s) supports %s (dirs %s), missing RimWorld %s (%s): "
                    "sync from Archmagi with sync_test_mods.py --only brrainz.rimbridgeserver "
                    "--also-mods /mnt/d/ClaudeWork/rimmandrake/instances/b/game/Mods --apply"
                    % (name, mod_ver, ",".join(sv or ()) or "none", ",".join(vdirs) or "none", mm, raw_ver)), None
        return None, None
    return None, "no local brrainz.rimbridgeserver in %s" % mods_dir


def check_tier_build(job, runner):
    import schema as S
    tier = S.tier_of(job)
    if not tier:
        return None
    r = subprocess.run([sys.executable, os.path.join(runner, "src", "RimMandrake", "Utils", "modset_builder.py"),
                        # budget: danger=a hung modset_builder holds the SteveDesktop worker's preflight, and so the lane;
                        # budget: longest=241s (the whole attest phase, an upper bound; testq done records, 14 days to
                        # budget: 2026-11-24)
                        "--tier", tier], cwd=runner, capture_output=True, text=True, timeout=2500)
    text = (r.stdout or "") + (r.stderr or "")
    if "REFUSING tier" in text or (r.returncode != 0 and "NOT INSTALLED" not in text):
        return "modset_builder --tier %s (plan) failed, exit %d: %s" % (tier, r.returncode, text.strip()[-300:])
    return None


def check(job, runner, clone=None, config=None, backups=None, env=None, audio_read=None, game_dir=None,
          display_read=None, hostname=None):
    """-> {"refused": [(check, reason)], "fixed": [note], "skipped": [note]}. Never raises: a crashed check is skipped."""
    env = os.environ if env is None else env
    res = {"refused": [], "fixed": [], "skipped": []}
    if env.get("TESTQ_PREFLIGHT") == "0":
        res["skipped"].append("TESTQ_PREFLIGHT=0")
        return res
    clone = clone or runner

    def run(name, fn):
        try:
            return fn()
        except Exception as e:      # noqa: BLE001
            res["skipped"].append("%s: %s: %s" % (name, type(e).__name__, str(e)[:120]))
            return None

    import schema as S
    if S.tier_of(job):
        MB = load_modset_builder(runner)
        if MB is None:
            res["skipped"].append("swap_marker: modset_builder not importable")
        else:
            cfg = config or MB.CONFIG
            # a runner clone not yet synced has no swap_book (its book was still BACKUPS); an unset agent storage is a skip
            book = lambda: backups or (MB.swap_book() if hasattr(MB, "swap_book") else MB.BACKUPS)
            r = run("swap_marker", lambda: check_swap_marker(job, MB, cfg, book(), env.get("TESTQ_PREFLIGHT_MARKER_FIX") != "0"))
            if r:
                if r[0]:
                    res["refused"].append(("swap_marker", r[0]))
                if r[1]:
                    res["fixed"].append(r[1])
        if env.get("TESTQ_PREFLIGHT_TIER_BUILD") == "1":
            why = run("tier_build", lambda: check_tier_build(job, runner))
            if why:
                res["refused"].append(("tier_build", why))
    r = run("dll_current", lambda: check_dll_current(job, clone))
    if r:
        if r[0]:
            res["refused"].append(("dll_current", r[0]))
        if r[1]:
            res["skipped"].append("dll_current: " + r[1])
    why = run("proof_lines", lambda: check_proof_lines(job, clone))
    if why:
        res["refused"].append(("proof_lines", why))
    if env.get("TESTQ_PREFLIGHT_AUDIO_DRIVER") != "0":
        r = run("audio_driver", lambda: check_audio_driver(audio_read or read_driver))
        if r:
            if r[0]:
                res["refused"].append(("audio_driver", r[0]))
            if r[1]:
                res["skipped"].append("audio_driver: " + r[1])
    if env.get("TESTQ_PREFLIGHT_RIMBRIDGE_VERSION") != "0":
        r = run("rimbridge_version", lambda: check_rimbridge_version(runner, game_dir=game_dir, env=env))
        if r:
            if r[0]:
                res["refused"].append(("rimbridge_version", r[0]))
            if r[1]:
                res["skipped"].append("rimbridge_version: " + r[1])
    if env.get("TESTQ_PREFLIGHT_DISPLAY_SLEEP") != "0":
        host = (hostname if hostname is not None else socket.gethostname()).lower()
        if host.startswith("stevedesktop") or env.get("TESTQ_PREFLIGHT_DISPLAY_SLEEP") == "1":
            r = run("display_sleep", lambda: check_display_sleep(display_read or read_display_timeout))
            if r:
                if r[0]:
                    res["refused"].append(("display_sleep", r[0]))
                if r[1]:
                    res["skipped"].append("display_sleep: " + r[1])
        else:
            res["skipped"].append("display_sleep: not SteveDesktop (%s)" % host)
    return res


def note_of(res):
    """One line for the result's note."""
    parts = ["PREFLIGHT refused: " + "; ".join("%s: %s" % x for x in res["refused"])] if res["refused"] else []
    parts += res["fixed"]
    return " | ".join(parts)[-390:]


if __name__ == "__main__":
    j = json.load(open(sys.argv[1]))
    runner = os.path.abspath(os.path.join(HERE, "..", ".."))
    print(json.dumps(check(j, runner), indent=1))
