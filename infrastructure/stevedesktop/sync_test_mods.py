#!/usr/bin/env python3
r"""Copy the third-party mods of the MINIMAL test list, and the JawaBench companion, to SteveDesktop.

STEVEDESKTOP_MODS_INSTALL_BRIDGE_AND_MINIMAL (2026-10-25). SteveDesktop's Steam login has none
of our Workshop subscriptions, and subscribing needs the Steam client's UI, which is not
scriptable from here. So every non-Ludeon, non-`mandrake.*` mod on
`infrastructure/state/modlists/ModsConfig.MINIMAL.xml` is copied from Archmagi's Workshop
folder into SteveDesktop's `RimWorld\Mods\<workshop id>` as a local mod (RimWorld loads by packageId;
the folder name does not matter). Our own mods are not copied here: the runner clone deploys
them with deploy_custom_mods.py, exactly as on Archmagi.

The companion is THIS clone's build (src/RimMandrake/bridgetools/artifacts/, from build.py --gm), never
Archmagi's game copy: it must be FRESH - its embedded source hash equal to the companion sources at HEAD
(bridgetools/companion_identity.py) - or nothing is sent. It goes to the worker's inbox
`$STEVE_TESTQ_HOME/companion/` (default /mnt/d/RimTest/testq), not the game folder: the game holds the DLL
mapped while it runs, so the worker's deploy phase installs it with the game down at the next job
(STEVE_COMPANION_FIX_DLL_STALE_NO_PRIORITIES, 2026-10-29: this script used to copy Archmagi's game copy and
call it "same" on file count + byte total; a PE file is 512-byte aligned, so a rebuild from other source
routinely has the same size, and SteveDesktop ran droid_dig on a companion missing manualPrioritiesOn).
The companion is compared by sha256.

    python3 infrastructure/stevedesktop/sync_test_mods.py            # plan: what would go where
    python3 infrastructure/stevedesktop/sync_test_mods.py --apply    # stream each folder over ssh
    ... --only PACKAGEID --also-mods <Steve2's Mods>                 # one mod, into both Steve games' Mods
    ... --sites [--also-saves <Steve2's Saves>] --apply              # the testq tick's copy: site saves + def settings
    ... --def-settings [--also-saves <Steve2's Saves>]               # ArchBig's Cherry Picker settings on each game?
                                                                     # exit 0 yes, 1 no, 2 could not look

Runs on Archmagi WSL. `--def-settings` also runs on SteveDesktop (target commands under bash there, ArchBig's Config
read over ssh from `$ARCHMAGI_WSL`). Target: `$STEVE_WSL` (default mandrake@stevedesktop-wsl) and
`$STEVE_GAME_WSL` (default /mnt/d/SteamLibrary/steamapps/common/RimWorld). A folder already
present with the same file count and byte total is skipped. A target that cannot be read (ssh down)
is UNMEASURED and a source folder absent here is MISSING; both exit 1, never 'same' or 'copy'.
"""
import argparse
import json
import os
import re
import shlex
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "bridgetools"))
import companion_identity as CI  # noqa: E402
import game_paths as gp  # noqa: E402
from rimworld_loadset import parse_mods_config  # noqa: E402

MINIMAL = os.path.join(REPO, "infrastructure", "state", "modlists", "ModsConfig.MINIMAL.xml")
TARGET = os.environ.get("STEVE_WSL", "mandrake@stevedesktop-wsl")
GAME = os.environ.get("STEVE_GAME_WSL", "/mnt/d/SteamLibrary/steamapps/common/RimWorld")
INBOX = os.environ.get("STEVE_TESTQ_HOME", "/mnt/d/RimTest/testq") + "/companion"
ARTIFACT = os.path.join(REPO, "src", "RimMandrake", "bridgetools", "artifacts", "BridgeTools", "JawaBench")
_SSH_OPTS = "ssh -o BatchMode=yes -o ConnectTimeout=8 -o LogLevel=ERROR"


def on_target():
    """True when this runs on SteveDesktop itself: its own sshd refuses a connection from itself (measured 2026-11-28),
    so a target command runs here under bash instead."""
    import socket
    return socket.gethostname().lower() == TARGET.split("@")[-1].lower().replace("-wsl", "")


SSH = (shlex.split(os.environ["TESTQ_SSH"]) + [TARGET] if os.environ.get("TESTQ_SSH")
       else ["bash", "-c"] if on_target() else shlex.split(_SSH_OPTS) + [TARGET])
_SKIP = re.compile(r"<(modDependencies\w*|loadAfter\w*|loadBefore\w*|incompatibleWith\w*)>.*?</\1>", re.S)


def own_package_id(about):
    """The mod's OWN packageId: the first one outside dependency/load-order blocks
    (About.xml often names Harmony in modDependencies before its own id)."""
    with open(about, encoding="utf-8", errors="replace") as f:
        m = re.search(r"<packageId>\s*([^<\s]+)", _SKIP.sub("", f.read()))
    return m.group(1).lower() if m else None


def wanted(path=None):
    """Third-party ids of <activeMods> only (parsed, not grepped: a commented-out <li> or another list must not count)."""
    ids, _ = parse_mods_config(path or MINIMAL)
    out = []
    for i in ids:
        if i.startswith(("ludeon.", "mandrake.")) or i in out:
            continue
        out.append(i)
    return out


def sync_ids():
    """The MINIMAL list's third-party ids and the one mod that modset_builder adds to every tier where it is installed
    (CHERRY): without it SteveDesktop built each tier one mod short of Archmagi's, so the build match counted no row made
    there (2026-11-24)."""
    import modset_builder
    ids = wanted()
    return ids + [i for i in (modset_builder.CHERRY,) if i not in ids]


def locate(ids):
    found = {}
    for d in sorted(os.listdir(gp.WORKSHOP)):
        about = os.path.join(gp.WORKSHOP, d, "About", "About.xml")
        if os.path.isfile(about):
            pid = own_package_id(about)
            if pid in ids and pid not in found:
                found[pid] = os.path.join(gp.WORKSHOP, d)
    return found


def tally(path):
    n = b = 0
    for root, _, files in os.walk(path):
        for f in files:
            n += 1
            b += os.path.getsize(os.path.join(root, f))
    return n, b


def remote_tally(path):
    """(files, bytes) on the target; (0, 0) for an absent folder; None when the target could not be read
    (ssh failed or printed no tally) - unread is not empty."""
    cmd = "cd %s 2>/dev/null && find . -type f -printf '%%s\\n' | awk '{n++; b+=$1} END {print n+0, b+0}' || echo 0 0" % shlex.quote(path)
    try:
        # budget: danger=a hung ssh holds the sync, and the tick that runs it; its reach leaves no record; no record of its run
        r = subprocess.run(SSH + [cmd], capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        return None
    f = r.stdout.split()
    if r.returncode or len(f) != 2 or not all(x.isdigit() for x in f):
        return None
    return int(f[0]), int(f[1])


def remote_sha(path):
    """sha256 of the file on the target; "" when it is absent; None when the target could not be read."""
    q = shlex.quote(path)
    cmd = "if [ -f %s ]; then sha256sum %s | cut -d' ' -f1; else echo absent; fi" % (q, q)
    try:
        # budget: danger=a hung ssh holds the sync, and the tick that runs it; its reach leaves no record; no record of its run
        r = subprocess.run(SSH + [cmd], capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        return None
    out = r.stdout.strip()
    if r.returncode or not (out == "absent" or re.fullmatch(r"[0-9a-f]{64}", out)):
        return None
    return "" if out == "absent" else out


def push_file(src, dest_dir):
    """Stream one file into `dest_dir` on the target under its own name (a .part, then an atomic mv)."""
    d, f = shlex.quote(dest_dir), shlex.quote(dest_dir + "/" + os.path.basename(src))
    with open(src, "rb") as fh:
        r = subprocess.run(SSH + ["set -e; mkdir -p %s; cat > %s.part; mv %s.part %s" % (d, f, f, f)], stdin=fh,
                           # budget: danger=a hung ssh holds the push, and the tick that runs it; never reached in the 14 days
                           # budget: to 2026-11-24; no record of its run
                           capture_output=True, timeout=600)
    if r.returncode:
        raise RuntimeError("push %s failed: ssh=%s %s" % (src, r.returncode, r.stderr.decode(errors="replace").strip()))


def companion(apply):
    """Stage this clone's companion build in the worker's inbox -> 0 ok / 1 refused, unread or mismatched."""
    v = CI.verdict(os.path.join(ARTIFACT, CI.DLL_NAME), REPO, "HEAD")
    if v["state"] != "FRESH":
        print("%s JawaBench companion: %s - not sent; build it here first: python3 src/RimMandrake/bridgetools/"
              "build.py --gm" % (v["state"], CI.describe(v)))
        return 1
    dest = INBOX + "/" + CI.DLL_NAME
    remote = remote_sha(dest)
    if remote is None:
        print("UNMEASURED JawaBench companion: could not read %s on %s (ssh failed)" % (dest, TARGET))
        return 1
    state = "same" if remote == v["dll_sha256"] else "copy"
    print("%-4s %-42s sha256 %s (source hash %s) -> %s" % (state, "JawaBench companion", v["dll_sha256"][:12],
                                                          v["embedded"][:12], dest))
    if state == "copy" and apply:
        push_file(v["dll"], INBOX)
        after = remote_sha(dest)
        print("     %s (target sha256 %s; the next testq job installs it with the game down)" % (
            "ok" if after == v["dll_sha256"] else "MISMATCH", "unreadable" if after is None else after[:12] or "absent"))
        return 0 if after == v["dll_sha256"] else 1
    return 0


def push(src, dest_parent, name):
    """tar `src` as `name` into `dest_parent` on the target, replacing what is there."""
    if not re.match(r"^[\w.-]+$", name):
        raise ValueError("unsafe folder name %r" % name)
    p, part = shlex.quote(dest_parent), name + ".part"
    rcmd = (f"set -e; mkdir -p {p}; cd {p}; rm -rf {part}; mkdir {part}; tar -xf - -C {part}; "
            f"rm -rf {name}; mv {part}/{name} {name}; rmdir {part}")
    tar = subprocess.Popen(["tar", "-cf", "-", "-C", os.path.dirname(src), "--transform",
                            "s,^%s,%s," % (re.escape(os.path.basename(src)), name), os.path.basename(src)],
                           stdout=subprocess.PIPE)
    # budget: danger=a hung ssh holds the push, and the tick that runs it; never reached in the 14 days to 2026-11-24; no record
    # budget: of its run
    r = subprocess.run(SSH + [rcmd], stdin=tar.stdout, capture_output=True, text=True, timeout=1800)
    tar.stdout.close()
    tar.wait()
    if tar.returncode or r.returncode:
        raise RuntimeError("push %s failed: tar=%s ssh=%s %s" % (src, tar.returncode, r.returncode, r.stderr.strip()))


SAVES_WSL = os.environ.get("STEVE_SAVES_WSL")    # else read on SteveDesktop (remote_saves): one env per machine
ENV_SH = os.environ.get("STEVE_ENV_SH", "~/rm/runner/infrastructure/stevedesktop/testcentre_env.sh")


def remote_saves():
    """SteveDesktop's Saves folder (WSL form), from its own testcentre_env.sh (RM_GAME_USERDATA, game_paths' seam);
    None when it could not be read."""
    if SAVES_WSL:
        return SAVES_WSL
    try:
        r = subprocess.run(SSH + ['. %s >/dev/null 2>&1; echo "${RM_GAME_USERDATA:-}"' % ENV_SH], capture_output=True,
                           # budget: danger=a hung ssh holds the sync, and the tick that runs it; its reach leaves no record; no
                           # budget: record of its run
                           text=True, timeout=60)
    except subprocess.TimeoutExpired:
        return None
    out = r.stdout.strip().splitlines()[-1:] if r.stdout.strip() else []
    if r.returncode or not out or not out[0].startswith("/"):
        return None
    return out[0].rstrip("/") + "/Saves"
REGISTRY = os.path.join(REPO, "src", "RimMandrake", "Utils", "modcheck", "test_site_saves.json")


def site_saves(apply, registry=REGISTRY, saves=None, extra=()):
    """Copy every registered test-site save (test_site_saves.json) that SteveDesktop lacks or holds in another version
    -> 0 ok / 1 when a save is missing here, unread there, or did not arrive whole. RIMMANDRAKE_ROUTE_PYRE_TESTQ_OFF_
    STEVE_NO_SITE_THERE: SteveDesktop's Saves held no Pyrelands site, so `rimworld/load_game` of the registered save did
    nothing and every Pyrelands job polled 420 s and read UNMEASURED SITE (5 jobs since 2026-11-19, 0 PASS). Compared by
    sha256, never by size (a rebuilt save may keep its size). EXTRA: more Saves folders on SteveDesktop that get the same
    saves (Steve2's, `--also-saves`; design/specs/2026-11-23-steve-two-games-lane/boundary.md)."""
    saves = saves or gp.SAVES
    try:
        with open(registry, encoding="utf-8") as f:
            reg = json.load(f)
    except (OSError, ValueError) as e:
        print("UNMEASURED site saves: %s unreadable (%s)" % (registry, e))
        return 1
    there = remote_saves()
    if not there:
        print("UNMEASURED site saves: Guardian's Saves folder unread (RM_GAME_USERDATA from %s on %s)"
              % (ENV_SH, TARGET))
        return 1
    bad = 0
    targets = [there] + [x for x in extra if x and x != there]
    for site, e in sorted(reg.items()):
        name = (e or {}).get("save") if isinstance(e, dict) else None
        if not name:
            continue
        src = os.path.join(saves, name + ".rws")
        if not os.path.isfile(src):
            print("MISSING site %s: %s is not in %s here" % (site, name, saves))
            bad += 1
            continue
        want = CI.sha256(src) if hasattr(CI, "sha256") else _sha256(src)
        for there in targets:
            got = remote_sha(there + "/" + name + ".rws")
            if got is None:
                print("UNMEASURED site %s: could not read %s in %s on %s (ssh failed)" % (site, name, there, TARGET))
                bad += 1
                continue
            state = "same" if got == want else "copy"
            print("%-4s site %-13s %-44s %6.1f MB -> %s" % (state, site, name, os.path.getsize(src) / 1e6, there))
            if state == "copy" and apply:
                push_file(src, there)
                after = remote_sha(there + "/" + name + ".rws")
                bad += after != want
                print("     %s (target sha %s)" % ("ok" if after == want else "MISMATCH", (after or "unreadable")[:12]))
    return 1 if bad else 0


DEF_CONFIG_SRC = os.environ.get("STEVE_DEF_CONFIG_SRC")  # else ArchBig's own Config (game_instance.a_config_dir)
ARCHMAGI = os.environ.get("ARCHMAGI_WSL", "mandrake@archmagi-wsl")     # where ArchBig's Config is, read from SteveDesktop


def _fetch_archbig(path):
    """The bytes of ArchBig's file PATH (WSL form) read over ssh from SteveDesktop; None when unread or absent."""
    try:
        r = subprocess.run(shlex.split(_SSH_OPTS) + [ARCHMAGI, "cat %s" % shlex.quote(path)], capture_output=True,
                           # budget: danger=a hung ssh to Archmagi holds the sync; longest=1s (76 KB in 0.76 s,
                           # budget: SteveDesktop, 2026-11-28)
                           timeout=120)
    except subprocess.TimeoutExpired:
        return None
    return r.stdout if r.returncode == 0 and r.stdout else None


def def_source():
    """-> [(name, bytes or None, where)] for each def-shaping file (game_instance.DEF_SHAPING_SETTINGS, the one list, so
    ArchSmall and the Steve games get the same files): ArchBig's own copy, read here on Archmagi, or over ssh from
    SteveDesktop. None: could not read it."""
    import game_instance as GI
    src = None if (not DEF_CONFIG_SRC and on_target()) else (DEF_CONFIG_SRC or GI.a_config_dir())
    out = []
    for n in GI.DEF_SHAPING_SETTINGS:
        if src is None:
            w = "%s/Config/%s" % (gp._DEF_LOW_WSL, n)
            out.append((n, _fetch_archbig(w), "%s:%s" % (ARCHMAGI, w)))
            continue
        p = os.path.join(src, n)
        if os.path.isfile(p):
            with open(p, "rb") as f:
                out.append((n, f.read(), p))
        else:
            out.append((n, None, p))
    return out


def def_source_digest():
    """sha256 over ArchBig's def-shaping files (name and bytes); None when one is unread. The tick's copy runs again
    when it moves."""
    import hashlib
    h = hashlib.sha256()
    for n, data, _ in def_source():
        if data is None:
            return None
        h.update(n.encode() + b"\0" + hashlib.sha256(data).hexdigest().encode())
    return h.hexdigest()


def push_bytes(data, dest_dir, name):
    """Stream DATA into `dest_dir`/NAME on the target (a .part, then an atomic mv)."""
    d, f = shlex.quote(dest_dir), shlex.quote(dest_dir + "/" + name)
    r = subprocess.run(SSH + ["set -e; mkdir -p %s; cat > %s.part; mv %s.part %s" % (d, f, f, f)], input=data,
                       # budget: danger=a hung ssh holds the push and its tick; longest=1s (76 KB in 0.76 s,
                       # budget: SteveDesktop, 2026-11-28)
                       capture_output=True, timeout=600)
    if r.returncode:
        raise RuntimeError("push %s failed: ssh=%s %s" % (name, r.returncode, r.stderr.decode(errors="replace").strip()))


def def_settings(apply, extra=()):
    """Put ArchBig's def-shaping mod settings (game_instance.DEF_SHAPING_SETTINGS: Cherry Picker's removal list) into the
    Config folder beside each target Saves folder: Steve1's, and EXTRA (Steve2's, `--also-saves`). Compared by sha256.
    -> 0 every target holds ArchBig's file (after the copy, with apply); 1 a target differs (plan) or did not take the
    copy; 2 could not look (ArchBig's file unread, or a target unread). Never deletes, never writes ArchBig's folder.
    Runs on Archmagi (the tick) and on SteveDesktop (on_target).
    RIMMANDRAKE_CHECK_STEVEDESKTOP_CHERRY_PICKER_SETTINGS_ARCHSMALL_HAD_NONE: Steve1 and Steve2 held no
    Mod_3521312241_Mod_CherryPicker.xml, so one mod list loaded more defs there than on ArchBig (ArchSmall's case,
    2026-11-27: 132 errors when its save loaded on ArchBig)."""
    import hashlib
    there = remote_saves()
    if not there:
        print("UNMEASURED def settings: Guardian's Saves folder unread (RM_GAME_USERDATA from %s on %s)"
              % (ENV_SH, TARGET))
        return 2
    targets = [os.path.dirname(x.rstrip("/")) + "/Config" for x in [there] + [x for x in extra if x and x != there]]
    unread = differ = 0
    for n, data, where in def_source():
        if data is None:
            print("UNMEASURED def settings %s: ArchBig's copy unread at %s" % (n, where))
            unread += 1
            continue
        want = hashlib.sha256(data).hexdigest()
        for cfg in targets:
            got = remote_sha(cfg + "/" + n)
            if got is None:
                print("UNMEASURED def settings %s: could not read %s on %s" % (n, cfg, TARGET))
                unread += 1
                continue
            state = "same" if got == want else "copy"
            print("%-4s def settings %-38s sha256 %s -> %s" % (state, n, want[:12], cfg))
            if state == "same":
                continue
            if not apply:
                differ += 1
                continue
            push_bytes(data, cfg, n)
            after = remote_sha(cfg + "/" + n)
            differ += after != want
            print("     %s (target sha %s; the game reads it at its next load)" % (
                "ok" if after == want else "MISMATCH", (after or "unreadable")[:12]))
    return 2 if unread else (1 if differ else 0)


def _sha256(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--apply", action="store_true", help="copy (default: plan only)")
    ap.add_argument("--sites", action="store_true", help="only the registered test-site saves (test_site_saves.json)")
    ap.add_argument("--also-saves", action="append", default=[], help="another Saves folder on Guardian (WSL form) "
                                                                      "that gets the same site saves (Steve2's)")
    ap.add_argument("--only", action="append", default=[], metavar="PACKAGEID", help="only these mods; no companion")
    ap.add_argument("--also-mods", action="append", default=[], help="another Mods folder on Guardian (WSL form) that "
                                                                     "gets the same mods (Steve2's)")
    ap.add_argument("--def-settings", action="store_true", help="only ArchBig's def-shaping mod settings (Cherry Picker), "
                                                                "into the Config beside each Saves folder; exit 0 every "
                                                                "game holds them, 1 one differs, 2 could not look")
    a = ap.parse_args()
    if a.def_settings:
        rc = def_settings(a.apply, extra=a.also_saves)
        if not a.apply:
            print("\nplan only; --apply copies")
        return rc
    if a.sites:     # the tick's copy: the site saves, and the mod settings that decide which defs those games load
        rc = site_saves(a.apply, extra=a.also_saves)
        rc = max(rc, def_settings(a.apply, extra=a.also_saves))
        if not a.apply:
            print("\nplan only; --apply copies")
        return rc
    ids = [i.lower() for i in a.only] or sync_ids()
    found = locate(ids)
    missing = [i for i in ids if i not in found]
    jobs = [(found[i], d, os.path.basename(found[i]), i) for d in [GAME + "/Mods"] + a.also_mods for i in ids if i in found]
    bad = 0 if a.only else companion(a.apply)
    for src, parent, name, label in jobs:
        if not os.path.isdir(src):          # an absent source tallies (0, 0) and would read 'same' as an absent target
            print("MISSING %s: source folder %s does not exist here" % (label, src))
            bad += 1
            continue
        local = tally(src)
        remote = remote_tally(parent + "/" + name)
        if remote is None:
            print("UNMEASURED %s: could not read %s/%s on %s (ssh failed)" % (label, parent, name, TARGET))
            bad += 1
            continue
        state = "same" if local == remote else "copy"
        print("%-4s %-42s %5d files %8.1f MB -> %s/%s" % (state, label, local[0], local[1] / 1e6, parent, name))
        if state == "copy" and a.apply:
            push(src, parent, name)
            after = remote_tally(parent + "/" + name)
            ok = after == local
            bad += not ok
            print("     %s (target now %s)" % ("ok" if ok else "MISMATCH",
                                             "unreadable" if after is None else "%d files, %d bytes" % after))
    for i in missing:
        print("MISSING %s: not in Archmagi's Workshop folder %s" % (i, gp.WORKSHOP))
    if not a.apply:
        print("\nplan only; --apply copies")
    return 1 if (missing or bad) else 0


if __name__ == "__main__":
    sys.exit(main())
